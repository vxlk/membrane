"""Flask integration for membrane responses."""

from __future__ import annotations

import functools
from typing import Callable

import numpy as np
from flask import Response, request

from membrane.wire import encode, MIME_TYPE


def membrane_response(fn: Callable) -> Callable:
    """Decorator that encodes numpy array returns as membrane wire format.

    The decorated function should return a numpy ndarray. The response is sent
    as raw bytes with direct_passthrough=True to avoid an extra copy —
    the numpy buffer goes straight to the socket.
    """

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        result = fn(*args, **kwargs)

        if not isinstance(result, np.ndarray):
            return result

        encoded = encode(result)

        return Response(
            encoded,
            mimetype=MIME_TYPE,
            direct_passthrough=True,
        )

    return wrapper


def enable_shared_memory(app, strict: bool = False) -> None:
    """Add COOP/COEP headers required for SharedArrayBuffer in the browser.

    These headers are applied once at startup via after_request, not per-response.

    Args:
        app: Flask application instance.
        strict: If True, use 'require-corp' COEP (blocks cross-origin resources
                without explicit CORP headers). Default False uses 'credentialless'
                which allows most cross-origin resources.
    """
    coep = "require-corp" if strict else "credentialless"

    @app.after_request
    def _add_isolation_headers(response):
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Embedder-Policy"] = coep
        return response
