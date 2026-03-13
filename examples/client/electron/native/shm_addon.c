/**
 * N-API addon: open named shared memory → ArrayBuffer (zero-copy).
 *
 * The returned ArrayBuffer is backed directly by the mmap'd shared memory
 * region. No memcpy — reads and writes go straight to the shared pages.
 * The mapping is released when V8 garbage-collects the ArrayBuffer.
 *
 * Windows: OpenFileMappingA / MapViewOfFile
 * POSIX:   shm_open / mmap
 */

#include <node_api.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

#define NAPI_CALL(env, call)                                    \
  do {                                                          \
    napi_status status = (call);                                \
    if (status != napi_ok) {                                    \
      const napi_extended_error_info* error_info = NULL;        \
      napi_get_last_error_info((env), &error_info);             \
      const char* msg = error_info->error_message;              \
      napi_throw_error((env), NULL, msg ? msg : "N-API error"); \
      return NULL;                                              \
    }                                                           \
  } while (0)

/* Ref-counted handle so multiple ArrayBuffers can share one mapping. */
typedef struct {
  void*  mapped;
  size_t size;
#ifdef _WIN32
  HANDLE hMap;   /* keep the file-mapping handle open */
#endif
} ShmRef;

/**
 * Release the shared memory mapping when V8 garbage-collects the ArrayBuffer.
 */
static void finalize_shm(napi_env env, void* data, void* hint) {
  (void)env;
  (void)data;
  ShmRef* ref = (ShmRef*)hint;
  if (!ref) return;

#ifdef _WIN32
  if (ref->mapped) UnmapViewOfFile(ref->mapped);
  if (ref->hMap)   CloseHandle(ref->hMap);
#else
  if (ref->mapped && ref->mapped != MAP_FAILED)
    munmap(ref->mapped, ref->size);
#endif

  free(ref);
}

/**
 * openSharedMemory(name: string, size: number) → ArrayBuffer
 *
 * Returns an external ArrayBuffer whose backing store IS the shared memory
 * region — zero copies.  Mutations made by other processes (e.g. a Python
 * server) are immediately visible through any TypedArray view over this buffer.
 */
static napi_value OpenSharedMemory(napi_env env, napi_callback_info info) {
  size_t argc = 2;
  napi_value args[2];
  NAPI_CALL(env, napi_get_cb_info(env, info, &argc, args, NULL, NULL));

  if (argc < 2) {
    napi_throw_error(env, NULL, "openSharedMemory requires (name, size)");
    return NULL;
  }

  /* Extract name string */
  char name[256];
  size_t name_len;
  NAPI_CALL(env, napi_get_value_string_utf8(env, args[0], name, sizeof(name), &name_len));

  /* Extract size */
  int64_t size64;
  NAPI_CALL(env, napi_get_value_int64(env, args[1], &size64));
  size_t size = (size_t)size64;

  ShmRef* ref = (ShmRef*)calloc(1, sizeof(ShmRef));
  if (!ref) {
    napi_throw_error(env, NULL, "calloc failed");
    return NULL;
  }
  ref->size = size;

#ifdef _WIN32
  /* Windows: skip leading '/' in name for CreateFileMapping tag */
  const char* tag = name;
  if (tag[0] == '/') tag++;

  ref->hMap = OpenFileMappingA(FILE_MAP_READ, FALSE, tag);
  if (ref->hMap == NULL) {
    free(ref);
    napi_throw_error(env, NULL, "OpenFileMappingA failed");
    return NULL;
  }

  ref->mapped = MapViewOfFile(ref->hMap, FILE_MAP_READ, 0, 0, size);
  if (ref->mapped == NULL) {
    CloseHandle(ref->hMap);
    free(ref);
    napi_throw_error(env, NULL, "MapViewOfFile failed");
    return NULL;
  }
#else
  /* POSIX: shm_open + mmap */
  int fd = shm_open(name, O_RDONLY, 0);
  if (fd == -1) {
    free(ref);
    napi_throw_error(env, NULL, "shm_open failed");
    return NULL;
  }

  ref->mapped = mmap(NULL, size, PROT_READ, MAP_SHARED, fd, 0);
  close(fd);

  if (ref->mapped == MAP_FAILED) {
    free(ref);
    napi_throw_error(env, NULL, "mmap failed");
    return NULL;
  }
#endif

  /* Create an external ArrayBuffer backed directly by the mapped memory.
   * No memcpy — the ArrayBuffer IS the shared memory.
   * finalize_shm unmaps when V8 GCs the buffer. */
  napi_value ab;
  NAPI_CALL(env, napi_create_external_arraybuffer(
    env, ref->mapped, size, finalize_shm, ref, &ab));
  return ab;
}

static napi_value Init(napi_env env, napi_value exports) {
  napi_property_descriptor desc = {
    .utf8name = "openSharedMemory",
    .method = OpenSharedMemory,
    .attributes = napi_default,
  };
  NAPI_CALL(env, napi_define_properties(env, exports, 1, &desc));
  return exports;
}

NAPI_MODULE(NODE_GYP_MODULE_NAME, Init)
