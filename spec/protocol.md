# Membrane Wire Protocol v1

## Wire Format

All multi-byte integers are **little-endian**.

```
┌────────┬────────┬─────────┬──────────────────┬───────────────┐
│ dtype  │ ndim   │ flags   │ shape            │ data          │
│ u8     │ u8     │ u16 LE  │ ndim × u32 LE    │ raw bytes LE  │
└────────┴────────┴─────────┴──────────────────┴───────────────┘
```

### Header Fields

| Offset | Size | Field | Description |
|--------|------|-------|-------------|
| 0 | 1 | `dtype` | Element type code (see table below) |
| 1 | 1 | `ndim` | Number of dimensions (0–255) |
| 2 | 2 | `flags` | Reserved, must be 0 |
| 4 | `ndim × 4` | `shape` | Each dimension as u32 LE |
| `4 + ndim × 4` | remaining | `data` | Raw element bytes, little-endian |

### Dtype Codes

| Code | Type | Size (bytes) |
|------|------|-------------|
| 1 | `u8` | 1 |
| 2 | `u16` | 2 |
| 3 | `u32` | 4 |
| 4 | `i8` | 1 |
| 5 | `i16` | 2 |
| 6 | `i32` | 4 |
| 7 | `f32` | 4 |
| 8 | `f64` | 8 |

### MIME Type

`application/x-membrane`

### Data Layout

Elements are stored in **C-contiguous (row-major)** order. The total number of elements
is the product of all shape dimensions. For 0-dimensional arrays (scalars), `ndim=0`,
the shape section is empty, and data contains exactly one element.

### Empty Arrays

An array is empty when any shape dimension is 0. The data section has zero length.

## Shared Memory Descriptor

When using shared memory transport, the server returns a JSON descriptor instead
of the binary payload:

```json
{
  "shm": true,
  "name": "/membrane_<id>",
  "offset": 0,
  "size": 2400000,
  "dtype": 7,
  "shape": [100000, 3]
}
```

The client opens the named shared memory region and creates a typed array view
at the given offset/size. The wire-format header is NOT present in shared memory —
metadata is carried by the descriptor.

## Required Server Headers

Compliant servers **MUST** set these headers when shared memory transport is enabled:

```
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: credentialless
```

These headers enable `SharedArrayBuffer` in the browser (required post-Spectre).

- `credentialless` is the default (allows most cross-origin resources without CORP headers)
- Servers MAY use `require-corp` for stricter isolation
- Headers MUST be applied at server startup (middleware), not per-response
- Conformance tests SHOULD verify these headers are present
