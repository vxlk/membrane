# Membrane Examples

Runnable demos showing both transport modes: HTTP binary (remote) and shared memory (local zero-copy).

## Structure

```
examples/
├── server/
│   └── flask_server.py        Unified Flask server (all endpoints)
└── client/
    ├── electron/              Electron + N-API C addon
    └── tauri/                 Tauri + Rust mmap
```

All client examples connect to the same Flask server.

## Server

The unified server combines HTTP binary and shared memory endpoints:

```bash
cd examples/server
python flask_server.py
```

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Browser demo page (inline JS decoding) |
| `/api/points` | GET | 100,000 x 3 float32 random points (wire format) |
| `/api/image` | GET | 256 x 256 x 3 uint8 random image (wire format) |
| `/api/data` | GET | Shared memory descriptor (JSON) |
| `/api/mutate` | POST | Double all values in shared memory in-place |
| `/api/reset` | POST | Reset shared memory to `[1.0, 2.0, ..., 1024.0]` |
| `/api/read` | GET | Server-side read of current shared memory values |

The server creates a named shared memory region (`membrane_electron_demo`, 4096 bytes) at startup. The HTTP binary endpoints (`/api/points`, `/api/image`) use the `@membrane_response` decorator. The shm endpoints manage the named region directly.

## Client: Electron

See [`client/electron/README.md`](client/electron/README.md).

Zero-copy via a C N-API addon that calls `OpenFileMappingA`/`MapViewOfFile` (Windows) or `shm_open`/`mmap` (POSIX) and returns the mapped pages as an `ArrayBuffer` with no copy.

## Client: Tauri

See [`client/tauri/README.md`](client/tauri/README.md).

Zero-copy via Rust `windows-sys` or `libc` mmap, exposed as Tauri commands. The frontend is plain HTML/JS with no bundler.

## How the Zero-Copy Proof Works

Both client demos include a CLI `prove_zero_copy` tool and a GUI with the same 3-step flow:

```
1. Open SHM    → map the named region into process memory
2. Mutate      → server doubles values in-place (same physical pages)
3. Re-read     → read from the SAME mapped view (no re-open, no re-fetch)
```

If the re-read shows doubled values, the view is backed by the same physical memory — zero-copy is proven. No `memcpy`, no serialization, no IPC message passing. The TypedArray (JS) or `&[f32]` slice (Rust) points directly at the mmap'd pages that the Python process wrote to.
