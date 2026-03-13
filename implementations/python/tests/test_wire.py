"""Tests for membrane wire format encode/decode."""

import json
import os

import numpy as np
import pytest

from membrane.wire import encode, decode, DTYPE_TO_CODE, CODE_TO_DTYPE

CONFORMANCE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "conformance")
FIXTURES_DIR = os.path.join(CONFORMANCE_DIR, "fixtures")
VECTORS_PATH = os.path.join(CONFORMANCE_DIR, "vectors.json")


def load_vectors():
    with open(VECTORS_PATH) as f:
        return json.load(f)


# --- Round-trip tests for every dtype ---

@pytest.mark.parametrize("dtype", list(DTYPE_TO_CODE.keys()))
def test_roundtrip_1d(dtype):
    arr = np.array([1, 2, 3], dtype=dtype)
    encoded = encode(arr)
    decoded, shape = decode(encoded)
    assert shape == (3,)
    np.testing.assert_array_equal(decoded, arr)


@pytest.mark.parametrize("dtype", list(DTYPE_TO_CODE.keys()))
def test_roundtrip_scalar(dtype):
    arr = np.array(42, dtype=dtype)
    encoded = encode(arr)
    decoded, shape = decode(encoded)
    assert shape == ()
    np.testing.assert_array_equal(decoded, arr)


def test_roundtrip_2d():
    arr = np.array([[1, 2], [3, 4], [5, 6]], dtype=np.float32)
    encoded = encode(arr)
    decoded, shape = decode(encoded)
    assert shape == (3, 2)
    np.testing.assert_array_equal(decoded, arr)


def test_roundtrip_3d():
    arr = np.arange(24, dtype=np.float64).reshape(2, 3, 4)
    encoded = encode(arr)
    decoded, shape = decode(encoded)
    assert shape == (2, 3, 4)
    np.testing.assert_array_equal(decoded, arr)


def test_empty_array():
    arr = np.array([], dtype=np.float32)
    encoded = encode(arr)
    decoded, shape = decode(encoded)
    assert shape == (0,)
    assert len(decoded) == 0


def test_large_array():
    arr = np.arange(100_000, dtype=np.float32)
    encoded = encode(arr)
    decoded, shape = decode(encoded)
    assert shape == (100_000,)
    np.testing.assert_array_equal(decoded, arr)


def test_unsupported_dtype():
    arr = np.array([1 + 2j], dtype=np.complex64)
    with pytest.raises(ValueError, match="Unsupported dtype"):
        encode(arr)


def test_short_buffer():
    with pytest.raises(ValueError, match="too short"):
        decode(b"\x01")


def test_wrong_data_size():
    # Valid header for 1D f32 with shape [2] but only 4 bytes of data (need 8)
    import struct
    header = struct.pack("<BBH", 7, 1, 0) + struct.pack("<I", 2)
    data = header + b"\x00\x00\x00\x00"  # only 4 bytes, need 8
    with pytest.raises(ValueError, match="Data size mismatch"):
        decode(data)


# --- Conformance tests ---

@pytest.fixture
def vectors():
    return load_vectors()


def test_conformance_decode(vectors):
    """Decode each fixture .bin and verify against manifest."""
    for vec in vectors:
        filepath = os.path.join(FIXTURES_DIR, vec["file"])
        with open(filepath, "rb") as f:
            raw = f.read()
        arr, shape = decode(raw)
        assert list(shape) == vec["shape"], f"Shape mismatch for {vec['file']}"
        assert DTYPE_TO_CODE[arr.dtype] == vec["dtype"], f"Dtype mismatch for {vec['file']}"
        expected = np.array(vec["values"], dtype=arr.dtype).reshape(shape) if shape else np.array(vec["values"][0], dtype=arr.dtype)
        np.testing.assert_array_equal(arr, expected, err_msg=f"Values mismatch for {vec['file']}")


def test_conformance_encode(vectors):
    """Encode from manifest values and verify bytes match fixture."""
    for vec in vectors:
        dtype = CODE_TO_DTYPE[vec["dtype"]]
        shape = tuple(vec["shape"])
        values = np.array(vec["values"], dtype=dtype)
        if shape:
            values = values.reshape(shape)
        else:
            values = values.reshape(())  # scalar

        encoded = encode(values)

        filepath = os.path.join(FIXTURES_DIR, vec["file"])
        with open(filepath, "rb") as f:
            expected = f.read()
        assert bytes(encoded) == expected, f"Encode mismatch for {vec['file']}"


def test_conformance_roundtrip(vectors):
    """Encode → decode → values match for each fixture."""
    for vec in vectors:
        dtype = CODE_TO_DTYPE[vec["dtype"]]
        shape = tuple(vec["shape"])
        values = np.array(vec["values"], dtype=dtype)
        if shape:
            values = values.reshape(shape)
        else:
            values = values.reshape(())

        encoded = encode(values)
        decoded, dec_shape = decode(encoded)
        assert dec_shape == shape, f"Round-trip shape mismatch for {vec['file']}"
        np.testing.assert_array_equal(decoded, values, err_msg=f"Round-trip values mismatch for {vec['file']}")
