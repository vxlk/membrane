# Membrane

Zero-copy typed array transport between Python and JavaScript. HTTP binary when remote, shared memory when local.

Membrane defines a compact wire format for numpy/TypedArray data and a shared memory protocol that lets a Python server and a JS client read the **same physical pages** with no serialization and no copies.

## Architecture

```
membrane/
├── spec/                          Wire protocol specification
├── conformance/                   Cross-language test vectors
├── implementations/
│   └── python/                    Python encoder/decoder + Flask + shm pool
├── js/                            Platform-agnostic TypeScript client
└── examples/
    ├── server/                    Unified Flask server (HTTP + shm)
    └── client/
        ├── electron/              Electron zero-copy demo (N-API addon)
        └── tauri/                 Tauri zero-copy demo (Rust mmap)
```

**Layers:**

| Layer | What it does | Platform-specific? |
|-------|-------------|-------------------|
| `spec/` | Defines the binary wire format and shm descriptor JSON | No |
| `conformance/` | 27 binary fixtures + manifest for cross-language testing | No |
| `implementations/python/` | Reference encoder/decoder, Flask decorator, `SharedMemoryPool` | No (Python stdlib mmap) |
| `js/` | TypeScript client: auto-detects HTTP binary vs shm transport | No (injectable shm handler) |
| `examples/server/` | Flask server serving both HTTP binary and shm endpoints | No |
| `examples/client/electron/` | Electron app + N-API C addon for OS shared memory | Yes (C/N-API) |
| `examples/client/tauri/` | Tauri app + Rust mmap for OS shared memory | Yes (Rust/FFI) |

## Wire Format

```
┌────────┬────────┬─────────┬──────────────────┬───────────────┐
│ dtype  │ ndim   │ flags   │ shape            │ data          │
│ u8     │ u8     │ u16 LE  │ ndim × u32 LE    │ raw bytes LE  │
└────────┴────────┴─────────┴──────────────────┴───────────────┘
```

4-byte base header + shape + raw element data. MIME type: `application/x-membrane`. Full specification in [`spec/protocol.md`](spec/protocol.md).

**Supported types:** `u8`, `u16`, `u32`, `i8`, `i16`, `i32`, `f32`, `f64` (codes 1-8).

## Quick Start

### HTTP Binary Transport (Remote)

**Server** (Python):

```python
pip install numpy flask
```

```python
from flask import Flask
import numpy as np

# Add implementations/python to path (or pip install -e implementations/python)
from membrane.flask import membrane_response, enable_shared_memory

app = Flask(__name__)
enable_shared_memory(app)

@app.route("/api/points")
@membrane_response
def points():
    return np.random.randn(100_000, 3).astype(np.float32)
```

The `@membrane_response` decorator encodes the numpy return value into the wire format with `direct_passthrough=True` (numpy buffer goes straight to the socket, no extra copy).

**Client** (TypeScript):

```typescript
import { membrane } from "membrane-client";

const client = membrane("http://localhost:5000");
const { data, shape, dtype } = await client.get("/api/points");
// data: Float32Array(300000), shape: [100000, 3], dtype: 7
```

The client sends `Accept: application/x-membrane` and decodes the response into a TypedArray view over the response buffer (no copy).

### Shared Memory Transport (Local)

When the server and client run on the same machine, they can share a named memory region. The server returns a JSON descriptor instead of binary data:

```json
{ "shm": true, "name": "/membrane_demo", "offset": 0, "size": 4096, "dtype": 7, "shape": [1024] }
```

The client opens the same OS memory region and creates a TypedArray view directly over the mapped pages. When the server mutates the data, the client sees the changes immediately — no IPC, no copies.

To use shm transport, provide a `shmHandler` in client options:

```typescript
const client = membrane("http://localhost:5000", {
  shmHandler: (descriptor) => {
    // Platform-specific: open shared memory and return MembraneArray
    const buffer = addon.openSharedMemory(descriptor.name, descriptor.size);
    const view = new Float32Array(buffer, descriptor.offset, descriptor.shape.reduce((a, b) => a * b, 1));
    return { data: view, shape: descriptor.shape, dtype: descriptor.dtype };
  }
});
```

The `js/` package is intentionally platform-agnostic — it doesn't know how to open shared memory. That logic lives in the client examples (Electron N-API addon, Tauri Rust commands).

## Running the Examples

### Prerequisites

- Python 3.9+ with `numpy` and `flask`
- Node.js 18+

### Flask Server

```bash
cd examples/server
python flask_server.py
# Listening on http://localhost:5000
# Endpoints: /api/points, /api/image, /api/data, /api/mutate, /api/reset, /api/read
```

Open `http://localhost:5000` in a browser for a quick HTTP binary demo.

### Electron Zero-Copy Demo

```bash
cd examples/client/electron
npm install
node-gyp rebuild --directory=native   # build the C shared memory addon
npm run prove                          # CLI proof (start server first)
npm start                              # GUI demo (start server first)
```

### Tauri Zero-Copy Demo

```bash
cd examples/client/tauri/src-tauri
cargo build                                           # build the Tauri app
cargo run --features cli --bin prove-zero-copy         # CLI proof (start server first)
cargo tauri dev                                        # GUI demo (start server first)
```

### Verifying Zero-Copy

Both the Electron and Tauri examples include a `prove_zero_copy` tool that:

1. Resets server shared memory to `[1.0, 2.0, ..., 1024.0]`
2. Opens the shared memory region (mmap)
3. Reads values through a typed view
4. Tells the server to double all values in-place
5. Re-reads the **same view** without re-opening
6. If values changed: **PASS** — the view is backed by the same physical pages

## Testing

### JavaScript

```bash
cd js
npm install
npm run build
npx jest --forceExit
```

6 tests: conformance fixture decoding, edge cases (scalars, empty arrays, short buffers, unknown dtypes).

### Python

```bash
cd implementations/python
pip install -e ".[dev]"
pytest -v
```

35 tests: wire round-trips for all 8 dtypes, conformance (decode/encode/round-trip against fixtures), Flask decorator, COOP/COEP headers, SharedMemoryPool operations.

### Conformance

The `conformance/` directory contains 27 binary fixtures generated by the Python encoder. Both the JS and Python test suites decode these fixtures and verify against `vectors.json`. This ensures the two implementations produce and consume identical bytes.

To regenerate fixtures:

```bash
python conformance/generate.py
```

## How It Works

### HTTP Binary Transport

```
Python server                        JS client
─────────────                        ─────────
np.ndarray                           GET /api/points
  │                                  Accept: application/x-membrane
  ▼                                       │
encode(arr)                               │
  │  [dtype][ndim][flags][shape][data]     │
  ▼                                       ▼
Response(bytes,                      resp.arrayBuffer()
  mimetype=x-membrane,                    │
  direct_passthrough=True)                ▼
  │                                  decode(buffer)
  │  ← wire bytes (no copy) →            │
  ▼                                       ▼
socket.send()                        Float32Array view
                                     (zero-copy when aligned)
```

### Shared Memory Transport

```
Python server                        JS/Rust client
─────────────                        ──────────────
mmap.mmap(-1, size,                  GET /api/data → JSON descriptor
  tagname="tag")                          │
  │                                       ▼
write(arr.tobytes())                 open_shm(name, size)
  │                                       │
  │  ┌──────────────────────┐            │
  └──│  OS shared memory    │────────────┘
     │  (same physical      │
     │   pages)             │       Float32Array / &[f32]
     └──────────────────────┘       view over mapped pages
              │
              ▼
     Server mutates in-place
     Client sees changes instantly
```

## Project Layout Reference

| Path | Description |
|------|-------------|
| [`spec/protocol.md`](spec/protocol.md) | Wire format and shm descriptor specification |
| [`conformance/`](conformance/) | Test fixtures and generation script |
| [`implementations/python/`](implementations/python/) | Python package: `membrane.wire`, `membrane.shm`, `membrane.flask` |
| [`js/`](js/) | TypeScript client: `decode`, `membrane`, types |
| [`examples/server/`](examples/server/) | Unified Flask server (HTTP binary + shm endpoints) |
| [`examples/client/electron/`](examples/client/electron/) | Electron + N-API C addon demo |
| [`examples/client/tauri/`](examples/client/tauri/) | Tauri + Rust mmap demo |

## License

MIT
