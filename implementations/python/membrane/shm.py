"""Shared memory pool for zero-copy array transport."""

from __future__ import annotations

import mmap
import os
import uuid
from typing import Dict, Optional, Tuple

import numpy as np

from membrane.wire import DTYPE_TO_CODE, CODE_TO_DTYPE


class SharedMemoryPool:
    """Manages named shared memory regions for numpy arrays.

    On Windows uses named file mappings. On POSIX uses /dev/shm or mmap.
    """

    def __init__(self):
        self._regions: Dict[str, _ShmRegion] = {}

    def allocate(self, arr: np.ndarray, name: Optional[str] = None) -> dict:
        """Write an array into a shared memory region and return a descriptor.

        Returns a JSON-serializable dict with shm metadata.
        """
        arr = np.ascontiguousarray(arr)

        if name is None:
            name = f"/membrane_{uuid.uuid4().hex[:12]}"

        dtype_code = DTYPE_TO_CODE.get(arr.dtype)
        if dtype_code is None:
            raise ValueError(f"Unsupported dtype: {arr.dtype}")

        size = arr.nbytes
        region = _ShmRegion(name, size)
        region.write(arr.tobytes())
        self._regions[name] = region

        return {
            "shm": True,
            "name": name,
            "offset": 0,
            "size": size,
            "dtype": dtype_code,
            "shape": list(arr.shape),
        }

    def read(self, descriptor: dict) -> np.ndarray:
        """Read an array from shared memory using a descriptor."""
        name = descriptor["name"]
        dtype = CODE_TO_DTYPE[descriptor["dtype"]]
        shape = tuple(descriptor["shape"])
        offset = descriptor.get("offset", 0)
        size = descriptor["size"]

        region = self._regions.get(name)
        if region is None:
            region = _ShmRegion(name, size, create=False)

        raw = region.read(offset, size)
        arr = np.frombuffer(raw, dtype=dtype).reshape(shape)
        return arr

    def free(self, name: str) -> None:
        """Release a shared memory region."""
        region = self._regions.pop(name, None)
        if region is not None:
            region.close()

    def close(self) -> None:
        """Release all shared memory regions."""
        for region in self._regions.values():
            region.close()
        self._regions.clear()

    def __del__(self):
        self.close()


class _ShmRegion:
    """Low-level shared memory region backed by mmap."""

    def __init__(self, name: str, size: int, create: bool = True):
        self.name = name
        self.size = size
        tag = name.lstrip("/")

        if os.name == "nt":
            # Windows: named file mapping
            if create:
                self._mmap = mmap.mmap(-1, size, tagname=tag)
            else:
                self._mmap = mmap.mmap(-1, size, tagname=tag, access=mmap.ACCESS_READ)
        else:
            # POSIX: use /dev/shm for true shared memory
            shm_path = f"/dev/shm/{tag}"
            if create:
                fd = os.open(shm_path, os.O_CREAT | os.O_RDWR, 0o600)
                os.ftruncate(fd, size)
            else:
                fd = os.open(shm_path, os.O_RDONLY)
            self._mmap = mmap.mmap(fd, size)
            os.close(fd)
            self._shm_path = shm_path

    def write(self, data: bytes) -> None:
        self._mmap.seek(0)
        self._mmap.write(data)

    def read(self, offset: int, size: int) -> bytes:
        self._mmap.seek(offset)
        return self._mmap.read(size)

    def close(self) -> None:
        if self._mmap is not None:
            self._mmap.close()
            self._mmap = None
        # Unlink POSIX shm
        if os.name != "nt" and hasattr(self, "_shm_path"):
            try:
                os.unlink(self._shm_path)
            except OSError:
                pass
