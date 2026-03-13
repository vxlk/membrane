"""Membrane wire format encoder/decoder.

Wire format:
  [dtype: u8][ndim: u8][flags: u16 LE][shape: ndim × u32 LE][data: raw bytes LE]
"""

from __future__ import annotations

import struct
from typing import Dict, Tuple

import numpy as np

# dtype code <-> numpy dtype
DTYPE_TO_CODE: Dict[np.dtype, int] = {
    np.dtype("uint8"): 1,
    np.dtype("uint16"): 2,
    np.dtype("uint32"): 3,
    np.dtype("int8"): 4,
    np.dtype("int16"): 5,
    np.dtype("int32"): 6,
    np.dtype("float32"): 7,
    np.dtype("float64"): 8,
}

CODE_TO_DTYPE: Dict[int, np.dtype] = {v: k for k, v in DTYPE_TO_CODE.items()}

MIME_TYPE = "application/x-membrane"


def encode(arr: np.ndarray) -> bytearray:
    """Encode a numpy array into the membrane wire format."""
    # Preserve original ndim/shape before ascontiguousarray (which promotes 0D → 1D)
    ndim = arr.ndim
    shape = arr.shape

    arr = np.ascontiguousarray(arr)
    if not arr.dtype.newbyteorder("<") == arr.dtype:
        arr = arr.astype(arr.dtype.newbyteorder("<"))

    dtype_code = DTYPE_TO_CODE.get(arr.dtype)
    if dtype_code is None:
        raise ValueError(f"Unsupported dtype: {arr.dtype}")

    # Header: dtype(u8) + ndim(u8) + flags(u16) + shape(ndim × u32)
    header = struct.pack("<BBH", dtype_code, ndim, 0)
    if ndim > 0:
        header += struct.pack(f"<{ndim}I", *shape)

    buf = bytearray(header)
    buf += arr.tobytes()
    return buf


def decode(data: bytes | bytearray | memoryview) -> Tuple[np.ndarray, Tuple[int, ...]]:
    """Decode membrane wire format bytes into (ndarray, shape).

    Returns the array and its shape tuple.
    """
    mv = memoryview(data) if not isinstance(data, memoryview) else data

    if len(mv) < 4:
        raise ValueError("Buffer too short for membrane header")

    dtype_code, ndim, flags = struct.unpack_from("<BBH", mv, 0)

    if dtype_code not in CODE_TO_DTYPE:
        raise ValueError(f"Unknown dtype code: {dtype_code}")

    header_size = 4 + ndim * 4
    if len(mv) < header_size:
        raise ValueError("Buffer too short for shape data")

    shape: Tuple[int, ...] = ()
    if ndim > 0:
        shape = struct.unpack_from(f"<{ndim}I", mv, 4)

    np_dtype = CODE_TO_DTYPE[dtype_code]
    raw = bytes(mv[header_size:])

    n_elements = 1
    for s in shape:
        n_elements *= s

    if len(raw) != n_elements * np_dtype.itemsize:
        raise ValueError(
            f"Data size mismatch: expected {n_elements * np_dtype.itemsize} bytes, "
            f"got {len(raw)}"
        )

    arr = np.frombuffer(raw, dtype=np_dtype)
    if ndim == 0:
        arr = arr.reshape(())
    elif shape:
        arr = arr.reshape(shape)

    return arr, shape
