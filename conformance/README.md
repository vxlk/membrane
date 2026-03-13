# Conformance Test Suite

Cross-language test vectors for the membrane wire format. Ensures the Python and JavaScript implementations encode and decode identically.

## Contents

```
conformance/
├── generate.py         Python script that generates all fixtures
├── vectors.json        Manifest: expected dtype, shape, and values for each fixture
└── fixtures/           27 binary .bin files in membrane wire format
```

## Fixtures

| Category | Files | Coverage |
|----------|-------|----------|
| Scalars (0D) | `scalar_{u8,u16,u32,i8,i16,i32,f32,f64}.bin` | All 8 dtypes as 0-dimensional arrays |
| 1D arrays | `1d_{u8,u16,u32,i8,i16,i32,f32,f64}.bin` | All 8 dtypes with boundary values |
| 2D arrays | `2d_{f32,i32,u8}.bin` | Multi-dimensional with varying shapes |
| 3D arrays | `3d_f64.bin` | Shape [2,3,4] sequential values |
| Non-square | `nonsquare_f32.bin`, `wide_f32.bin`, `tall_f32.bin` | Shapes [3,5], [1,10], [10,1] |
| Empty | `empty_f32.bin`, `empty_2d_f32.bin`, `empty_u8.bin` | Zero-element arrays (shape [0], [0,3]) |
| Large | `large_f32.bin` | 1,000,000 float32 elements |

## Manifest Format (`vectors.json`)

```json
[
  {
    "file": "scalar_u8.bin",
    "dtype": 1,
    "shape": [],
    "values": [42]
  },
  {
    "file": "2d_f32.bin",
    "dtype": 7,
    "shape": [3, 2],
    "values": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
  }
]
```

- `file` — Fixture filename in `fixtures/`
- `dtype` — Expected dtype code (1-8)
- `shape` — Expected shape (empty `[]` for scalars)
- `values` — Expected flat element values (row-major order)

## Usage in Tests

### Python (`implementations/python/tests/test_wire.py`)

```python
# Loads vectors.json, decodes each .bin, verifies dtype/shape/values match
# Also encodes from manifest values and verifies bytes match the .bin files
# Also tests encode -> decode round-trip
```

### JavaScript (`js/test/decode.test.ts`)

```typescript
// Loads vectors.json, decodes each .bin, verifies dtype/shape/values match
// Uses toBeCloseTo for f32 precision
```

## Regenerating Fixtures

```bash
python conformance/generate.py
```

This runs the Python reference encoder and produces all `.bin` files plus `vectors.json`. Run this when:

- Adding new dtypes to the wire format
- Adding new edge case fixtures
- Changing the wire format (breaking change)

After regenerating, re-run both test suites to verify:

```bash
cd implementations/python && pytest tests/test_wire.py -v
cd js && npx jest --forceExit
```

## Adding a New Fixture

1. Add a call to `add(name, arr)` in `generate.py`
2. Run `python conformance/generate.py`
3. Both test suites will automatically pick up the new vector from `vectors.json`
