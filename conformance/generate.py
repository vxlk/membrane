"""Generate conformance test fixtures using the Python reference encoder.

Run from repo root:
    python conformance/generate.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "implementations", "python"))

import numpy as np
from membrane.wire import encode, DTYPE_TO_CODE

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")
os.makedirs(FIXTURES_DIR, exist_ok=True)

vectors = []


def add(name: str, arr: np.ndarray):
    encoded = encode(arr)
    path = os.path.join(FIXTURES_DIR, name)
    with open(path, "wb") as f:
        f.write(encoded)
    vectors.append({
        "file": name,
        "dtype": DTYPE_TO_CODE[arr.dtype],
        "shape": list(arr.shape),
        "values": arr.flatten().tolist(),
    })


# --- Scalars (0D) ---
add("scalar_u8.bin", np.array(42, dtype=np.uint8))
add("scalar_u16.bin", np.array(1000, dtype=np.uint16))
add("scalar_u32.bin", np.array(100000, dtype=np.uint32))
add("scalar_i8.bin", np.array(-42, dtype=np.int8))
add("scalar_i16.bin", np.array(-1000, dtype=np.int16))
add("scalar_i32.bin", np.array(-100000, dtype=np.int32))
add("scalar_f32.bin", np.array(3.14, dtype=np.float32))
add("scalar_f64.bin", np.array(2.718281828459045, dtype=np.float64))

# --- 1D ---
add("1d_u8.bin", np.array([0, 1, 127, 255], dtype=np.uint8))
add("1d_u16.bin", np.array([0, 256, 65535], dtype=np.uint16))
add("1d_u32.bin", np.array([0, 65536, 4294967295], dtype=np.uint32))
add("1d_i8.bin", np.array([-128, 0, 127], dtype=np.int8))
add("1d_i16.bin", np.array([-32768, 0, 32767], dtype=np.int16))
add("1d_i32.bin", np.array([-2147483648, 0, 2147483647], dtype=np.int32))
add("1d_f32.bin", np.array([0.0, 1.0, -1.0, 3.14], dtype=np.float32))
add("1d_f64.bin", np.array([0.0, 1.0, -1.0, 2.718281828459045], dtype=np.float64))

# --- 2D ---
add("2d_f32.bin", np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]], dtype=np.float32))
add("2d_i32.bin", np.array([[1, 2, 3], [4, 5, 6]], dtype=np.int32))
add("2d_u8.bin", np.array([[0, 255], [128, 64]], dtype=np.uint8))

# --- 3D ---
add("3d_f64.bin", np.arange(24, dtype=np.float64).reshape(2, 3, 4))

# --- Non-square shapes ---
add("nonsquare_f32.bin", np.arange(15, dtype=np.float32).reshape(3, 5))
add("wide_f32.bin", np.arange(10, dtype=np.float32).reshape(1, 10))
add("tall_f32.bin", np.arange(10, dtype=np.float32).reshape(10, 1))

# --- Empty arrays ---
add("empty_f32.bin", np.array([], dtype=np.float32).reshape(0))
add("empty_2d_f32.bin", np.array([], dtype=np.float32).reshape(0, 3))
add("empty_u8.bin", np.array([], dtype=np.uint8))

# --- Large array ---
add("large_f32.bin", np.arange(1_000_000, dtype=np.float32))

# Write manifest
manifest_path = os.path.join(os.path.dirname(__file__), "vectors.json")
with open(manifest_path, "w") as f:
    json.dump(vectors, f, indent=2)

print(f"Generated {len(vectors)} fixtures in {FIXTURES_DIR}")
print(f"Manifest written to {manifest_path}")
