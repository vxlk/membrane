"""Membrane — typed array transport. HTTP when remote, shared memory when local."""

from membrane.wire import encode, decode, MIME_TYPE
from membrane.shm import SharedMemoryPool

__all__ = ["encode", "decode", "MIME_TYPE", "SharedMemoryPool", "membrane_response", "enable_shared_memory"]


def membrane_response(fn):
    """Lazy import to avoid hard Flask dependency."""
    from membrane.flask import membrane_response as _mr
    return _mr(fn)


def enable_shared_memory(app, strict=False):
    """Lazy import to avoid hard Flask dependency."""
    from membrane.flask import enable_shared_memory as _esm
    return _esm(app, strict=strict)
