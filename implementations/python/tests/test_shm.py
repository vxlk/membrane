"""Tests for shared memory pool."""

import numpy as np
import pytest

from membrane.shm import SharedMemoryPool


def test_allocate_and_read():
    pool = SharedMemoryPool()
    try:
        arr = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
        desc = pool.allocate(arr, name="/membrane_test_1")

        assert desc["shm"] is True
        assert desc["dtype"] == 7
        assert desc["shape"] == [3, 2] or desc["shape"] == [2, 2]
        assert desc["size"] == arr.nbytes

        result = pool.read(desc)
        np.testing.assert_array_equal(result, arr)
    finally:
        pool.close()


def test_allocate_1d():
    pool = SharedMemoryPool()
    try:
        arr = np.arange(100, dtype=np.int32)
        desc = pool.allocate(arr, name="/membrane_test_2")

        assert desc["dtype"] == 6
        assert desc["shape"] == [100]

        result = pool.read(desc)
        np.testing.assert_array_equal(result, arr)
    finally:
        pool.close()


def test_free():
    pool = SharedMemoryPool()
    try:
        arr = np.array([1, 2, 3], dtype=np.uint8)
        desc = pool.allocate(arr, name="/membrane_test_3")
        pool.free(desc["name"])
        assert desc["name"] not in pool._regions
    finally:
        pool.close()


def test_auto_name():
    pool = SharedMemoryPool()
    try:
        arr = np.array([1.0], dtype=np.float64)
        desc = pool.allocate(arr)
        assert desc["name"].startswith("/membrane_")
        result = pool.read(desc)
        np.testing.assert_array_equal(result, arr)
    finally:
        pool.close()


def test_unsupported_dtype():
    pool = SharedMemoryPool()
    try:
        arr = np.array([1 + 2j], dtype=np.complex64)
        with pytest.raises(ValueError, match="Unsupported dtype"):
            pool.allocate(arr)
    finally:
        pool.close()
