# Electron Zero-Copy Demo

Electron application that opens OS shared memory via a C N-API addon. Proves that the JavaScript `Float32Array` is backed by the same physical pages that the Python server writes to.

## Prerequisites

- Node.js 18+
- Python 3.9+ with `numpy` and `flask`
- `node-gyp` build tools (C compiler, Python, make)

## Setup

```bash
# 1. Build the native addon
npm install
node-gyp rebuild --directory=native

# 2. Start the server (in another terminal)
cd ../../server
python flask_server.py
```

## Running

### CLI Proof

```bash
npm run prove
# or: node prove_zero_copy.js
```

Output:

```
=== Membrane Zero-Copy Proof ===

1. Resetting shared memory to [1.0, 2.0, ..., 1024.0]
2. Fetching shm descriptor from server...
3. Opening shared memory via native addon (zero-copy)...
4. Initial read (first 10): [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
5. POST /api/mutate — server doubles all values in-place...
6. Re-read SAME TypedArray (first 10): [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0]

==================================================
PASS — ZERO-COPY VERIFIED
```

### GUI Demo

```bash
npm start
```

Three-button interface:
1. **Open SHM Region** — fetches the descriptor and maps the shared memory
2. **Mutate (x2)** — tells the server to double all values in-place
3. **Re-read Buffer** — re-reads the same mapped `Float32Array` (no re-open)

## How It Works

### Native Addon (`native/shm_addon.c`)

Single exported function: `openSharedMemory(name: string, size: number) -> ArrayBuffer`

- **Windows:** `OpenFileMappingA` + `MapViewOfFile`
- **POSIX:** `shm_open` + `mmap`
- Returns an **external ArrayBuffer** backed directly by the mapped memory via `napi_create_external_arraybuffer`
- No `memcpy` — the ArrayBuffer IS the shared memory
- A ref-counted `ShmRef` struct is attached as the hint to `finalize_shm`, which unmaps when V8 garbage-collects the buffer

### Preload Script (`preload.js`)

The preload bridges the native addon and the renderer:

- Loads the compiled addon from `native/build/Release/shm_addon`
- Exposes `membrane.openSharedMemory()`, `membrane.readBuffer()`, `membrane.mutateOnServer()`, `membrane.resetOnServer()` via `contextBridge`
- Keeps `currentBuffer` in preload scope (not cloned by contextBridge) so `readBuffer()` re-reads from the same mapped pages

### Architecture

```
Renderer (index.html)
  │
  │ contextBridge.exposeInMainWorld
  ▼
Preload (preload.js)
  │
  │ require(shm_addon)
  ▼
Native Addon (shm_addon.c)
  │
  │ OpenFileMappingA / shm_open + mmap
  ▼
OS Shared Memory  ◄──── Python Server (mmap)
```

## Files

| File | Description |
|------|-------------|
| `native/shm_addon.c` | N-API C addon: mmap -> external ArrayBuffer |
| `native/binding.gyp` | node-gyp build configuration |
| `shm.ts` | TypeScript types and helpers for shm (reference, not used at runtime) |
| `preload.js` | Electron preload: bridges addon and renderer |
| `prove_zero_copy.js` | Standalone CLI proof script |
| `main.js` | Electron main process |
| `index.html` | GUI demo frontend |
| `package.json` | Dependencies and scripts |
