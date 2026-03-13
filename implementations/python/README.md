# membrane (Python)

Reference implementation of the membrane wire format encoder/decoder, Flask integration, and shared memory pool.

## Installation

```bash
pip install -e "."            # core only (numpy)
pip install -e ".[flask]"     # with Flask support
pip install -e ".[dev]"       # with dev/test deps
```

Requires Python 3.9+ and numpy >= 1.21.

## Modules

### `membrane.wire`

Encoder and decoder for the membrane binary wire format.

```python
import numpy as np
from membrane.wire import encode, decode, MIME_TYPE

# Encode
arr = np.random.randn(1000, 3).astype(np.float32)
buf = encode(arr)  # bytearray: [dtype][ndim][flags][shape...][data]

# Decode
arr, shape = decode(buf)  # (np.ndarray, tuple)
# arr.dtype = float32, shape = (1000, 3)
```

**`encode(arr: np.ndarray) -> bytearray`**

Encodes a numpy array into the membrane wire format. Ensures C-contiguous layout and little-endian byte order. Supports 0D (scalar), 1D, and multi-dimensional arrays.

**`decode(data: bytes | bytearray | memoryview) -> tuple[np.ndarray, tuple[int, ...]]`**

Decodes membrane wire format bytes. Returns the array and its shape. Raises `ValueError` on malformed input (short buffer, unknown dtype, size mismatch).

**Constants:**

- `MIME_TYPE = "application/x-membrane"`
- `DTYPE_TO_CODE` — maps `np.dtype` to integer codes (1-8)
- `CODE_TO_DTYPE` — reverse mapping

### `membrane.flask`

Flask integration for serving membrane responses.

```python
from flask import Flask
from membrane.flask import membrane_response, enable_shared_memory

app = Flask(__name__)
enable_shared_memory(app)  # adds COOP/COEP headers

@app.route("/api/data")
@membrane_response
def get_data():
    return np.random.randn(100, 3).astype(np.float32)
```

**`@membrane_response`**

Decorator for Flask route functions. If the function returns a `np.ndarray`, it's encoded to the wire format and returned as a `Response` with `content-type: application/x-membrane` and `direct_passthrough=True` (no extra copy — numpy buffer goes straight to the socket). Non-ndarray returns pass through unmodified.

**`enable_shared_memory(app, strict=False)`**

Adds `Cross-Origin-Opener-Policy` and `Cross-Origin-Embedder-Policy` headers to all responses via `after_request`. These headers are required for `SharedArrayBuffer` in browsers (post-Spectre).

- Default: `COEP: credentialless` (allows most cross-origin resources)
- `strict=True`: `COEP: require-corp` (blocks cross-origin without explicit CORP headers)

### `membrane.shm`

Shared memory pool for zero-copy array transport between processes.

```python
from membrane.shm import SharedMemoryPool

pool = SharedMemoryPool()

# Allocate: writes array into named shared memory, returns descriptor
arr = np.arange(1024, dtype=np.float32)
descriptor = pool.allocate(arr, name="/my_region")
# {"shm": True, "name": "/my_region", "offset": 0, "size": 4096, "dtype": 7, "shape": [1024]}

# Read back
arr2 = pool.read(descriptor)
np.testing.assert_array_equal(arr, arr2)

# Cleanup
pool.free("/my_region")  # or pool.close() for all
```

**Platform details:**

- **Windows:** Named file mappings via `mmap.mmap(-1, size, tagname=tag)`
- **POSIX:** `/dev/shm/{tag}` files with `mmap`
- Regions are cleaned up on `pool.close()` or `pool.__del__()` (POSIX: unlinks `/dev/shm` files)

## Testing

```bash
pip install -e ".[dev]"
pytest -v
```

35 tests covering:

- **Wire format:** Round-trip encode/decode for all 8 dtypes, scalars, 2D/3D arrays, empty arrays, large arrays, error cases
- **Conformance:** Decode, encode, and round-trip against the shared fixture suite in `../../conformance/`
- **Flask:** `@membrane_response` decorator, non-array passthrough, COOP/COEP headers (default and strict)
- **Shared memory:** Allocate/read round-trip, auto-naming, multi-type arrays, cleanup

## API Summary

| Function | Module | Description |
|----------|--------|-------------|
| `encode(arr)` | `wire` | ndarray -> wire format bytes |
| `decode(data)` | `wire` | wire format bytes -> (ndarray, shape) |
| `@membrane_response` | `flask` | Flask decorator for membrane responses |
| `enable_shared_memory(app)` | `flask` | Add COOP/COEP headers to Flask app |
| `SharedMemoryPool()` | `shm` | Manage named shared memory regions |
| `pool.allocate(arr, name)` | `shm` | Write array to shm, return descriptor |
| `pool.read(descriptor)` | `shm` | Read array from shm descriptor |
| `pool.free(name)` | `shm` | Release a named region |
| `pool.close()` | `shm` | Release all regions |
