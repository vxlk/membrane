# membrane-client (JavaScript/TypeScript)

Platform-agnostic TypeScript client for the membrane wire format. Decodes membrane binary responses into TypedArray views (zero-copy when alignment permits) and auto-detects HTTP binary vs shared memory transport.

## Installation

```bash
npm install   # from the js/ directory
npm run build
```

## Usage

### HTTP Binary Transport

```typescript
import { membrane } from "membrane-client";

const client = membrane("http://localhost:5000");
const { data, shape, dtype } = await client.get("/api/points");

// data: Float32Array(300000) — view over the response ArrayBuffer
// shape: [100000, 3]
// dtype: 7 (float32)
```

The client sends `Accept: application/x-membrane` and decodes the binary response. The returned `data` is a TypedArray view directly into the response buffer — no copy when the data offset is aligned to the element size.

### Shared Memory Transport

When the server returns a JSON shm descriptor (`content-type: application/json` with `"shm": true`), the client delegates to a user-provided `shmHandler`:

```typescript
import { membrane, ShmDescriptor } from "membrane-client";

const client = membrane("http://localhost:5000", {
  shmHandler: (descriptor: ShmDescriptor) => {
    // Open OS shared memory (platform-specific)
    const buffer = nativeAddon.openSharedMemory(descriptor.name, descriptor.size);
    const view = new Float32Array(buffer, descriptor.offset, elementCount);
    return { data: view, shape: descriptor.shape, dtype: descriptor.dtype };
  }
});

const result = await client.get("/api/data");
// result.data is backed by shared memory — zero-copy
```

The `shmHandler` is **not** built into the client. It's injected by the platform-specific host (Electron preload, Tauri command, etc.). If an shm descriptor arrives without a handler configured, the client throws a descriptive error.

### Direct Decoding

```typescript
import { decode, MIME_TYPE } from "membrane-client";

const resp = await fetch(url, { headers: { Accept: MIME_TYPE } });
const buffer = await resp.arrayBuffer();
const { data, shape, dtype } = decode(buffer);
```

## API Reference

### `membrane(baseUrl, options?) -> MembraneClient`

Create a client for the given base URL.

**Options:**

| Option | Type | Description |
|--------|------|-------------|
| `transport` | `"http" \| "shm"` | Force transport mode (default: auto-detect) |
| `fetch` | `typeof fetch` | Custom fetch implementation (for Node.js or testing) |
| `shmHandler` | `(ShmDescriptor) => MembraneArray` | Handler for shared memory descriptors |

**Returns** a `MembraneClient` with:

- `get(path: string): Promise<MembraneArray>` — Fetch and decode a membrane response

### `decode(buffer: ArrayBuffer) -> MembraneArray`

Decode a membrane wire format buffer.

**Returns:** `{ data: TypedArray, shape: number[], dtype: number }`

- `data` — A typed array view over the buffer (Uint8Array, Float32Array, etc.)
- `shape` — Dimension sizes (empty array `[]` for scalars)
- `dtype` — Type code (1-8)

Creates a zero-copy view when `headerSize % elementSize === 0` (true for most cases). Falls back to `buffer.slice()` when alignment doesn't permit.

### Types

```typescript
interface MembraneArray {
  data: TypedArray;
  shape: number[];
  dtype: number;
}

interface ShmDescriptor {
  shm: true;
  name: string;
  offset: number;
  size: number;
  dtype: number;
  shape: number[];
}

type TypedArray = Uint8Array | Uint16Array | Uint32Array
               | Int8Array  | Int16Array  | Int32Array
               | Float32Array | Float64Array;
```

### Constants

- `MIME_TYPE = "application/x-membrane"`

## Testing

```bash
npm run build
npx jest --forceExit
```

6 tests:

- **Conformance:** Decodes all 27 binary fixtures and verifies against `vectors.json`
- **Edge cases:** Short buffer, unknown dtype, data size mismatch, scalar (0D), empty array

## Design Decisions

**Why is `shmHandler` injectable?** Opening OS shared memory requires native code (N-API, Rust FFI, etc.) that varies by platform. The `js/` package stays pure TypeScript with no native dependencies. Platform-specific shm logic lives in the example clients:

- **Electron:** C N-API addon (`examples/client/electron/native/shm_addon.c`)
- **Tauri:** Rust mmap commands (`examples/client/tauri/src-tauri/src/shm.rs`)

**Why `direct_passthrough`?** On the server side, the Flask `@membrane_response` decorator uses `direct_passthrough=True` so the encoded bytes are written directly to the socket without Flask copying them into its internal response buffer. Combined with the client's zero-copy decode, the full pipeline can transfer a 100k-element array with no intermediate copies.
