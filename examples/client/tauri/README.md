# Tauri Zero-Copy Demo

Tauri v2 application that opens OS shared memory via Rust `mmap`. Proves that the Rust `*mut u8` pointer (and the `&[f32]` slice over it) reads the same physical pages that the Python server writes to.

No npm, no bundler — the frontend is a single `ui/index.html` that uses `window.__TAURI__.core.invoke()`.

## Prerequisites

- Rust toolchain (stable)
- Python 3.9+ with `numpy` and `flask`
- Tauri v2 CLI: `cargo install tauri-cli --version "^2"`

## Setup

```bash
# Start the server (in another terminal)
cd ../../server
python flask_server.py
```

## Running

### CLI Proof

```bash
cd src-tauri
cargo run --features cli --bin prove-zero-copy
```

Output:

```
=== Membrane Zero-Copy Proof (Rust) ===

1. Resetting shared memory to [1.0, 2.0, ..., 1024.0]
2. Fetching shm descriptor from server...
3. Opening shared memory via mmap (zero-copy)...
4. Initial read (first 10): [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
5. POST /api/mutate — server doubles all values in-place...
6. Re-read SAME slice (first 10): [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0]

==================================================
PASS — ZERO-COPY VERIFIED
```

### GUI Demo

```bash
cd src-tauri
cargo tauri dev
```

Three-button interface (same flow as the Electron demo):
1. **Open SHM Region** — fetches the descriptor from Flask, then invokes the Rust `open_shm` command to mmap the region
2. **Mutate (x2)** — calls `POST /api/mutate` on the Flask server
3. **Re-read Buffer** — invokes the Rust `read_shm` command to re-read from the same mapped pointer

## How It Works

### Shared Memory (`src-tauri/src/shm.rs`)

Platform-specific mmap:

- **Windows:** `OpenFileMappingA` + `MapViewOfFile` via `windows-sys`
- **POSIX:** `shm_open` + `mmap` via `libc`

Returns a `*mut u8` pointer to the mapped region. Same approach as the C N-API addon but in Rust.

### Tauri Commands (`src-tauri/src/main.rs`)

Two commands exposed to the frontend:

**`open_shm(name, size, offset, dtype, shape)`**
- Calls `shm::open_shm()` to map the named region
- Stores the pointer in `ShmState` (a `Mutex<Option<(*mut u8, usize)>>`)
- Returns a JSON preview of the first 20 values

**`read_shm(offset, dtype, shape)`**
- Re-reads from the SAME mapped pointer stored in state
- No new mmap call — this is the zero-copy proof
- Returns the current first 20 values

### Standalone Proof Binary (`src-tauri/src/bin/prove_zero_copy.rs`)

A CLI binary that:
1. Uses `ureq` for HTTP to the Flask server (feature-gated behind `cli`)
2. Uses the same `shm.rs` module for mmap
3. Creates a `&[f32]` slice from the mapped pointer
4. Demonstrates that the slice reflects server-side mutations without re-mapping

### Frontend (`ui/index.html`)

Plain HTML/JS — no build step, no npm. Uses `window.__TAURI__.core.invoke()` (enabled by `withGlobalTauri: true` in `tauri.conf.json`) to call the Rust commands. Makes direct `fetch()` calls to the Flask server for `/api/mutate`.

### Architecture

```
Frontend (ui/index.html)
  │
  │ window.__TAURI__.core.invoke("open_shm", {...})
  ▼
Tauri IPC
  │
  ▼
Rust Commands (src/main.rs)
  │
  │ shm::open_shm(name, size)
  ▼
OS Shared Memory  ◄──── Python Server (mmap)
```

### CSP Note

`tauri.conf.json` includes `connect-src http://localhost:5000` in the CSP to allow the frontend to `fetch()` directly from the Flask server for mutation/reset endpoints.

## Files

| File | Description |
|------|-------------|
| `src-tauri/src/shm.rs` | Platform-specific mmap (Windows + POSIX) |
| `src-tauri/src/main.rs` | Tauri app, ShmState, open_shm/read_shm commands |
| `src-tauri/src/bin/prove_zero_copy.rs` | Standalone CLI zero-copy proof |
| `src-tauri/Cargo.toml` | Dependencies (tauri, windows-sys, libc, ureq) |
| `src-tauri/build.rs` | Tauri build script |
| `src-tauri/tauri.conf.json` | App config, CSP, frontendDist |
| `ui/index.html` | GUI frontend (no bundler) |

## Cargo Features

| Feature | Default | Description |
|---------|---------|-------------|
| `cli` | No | Enables `ureq` HTTP client for the `prove-zero-copy` binary |
