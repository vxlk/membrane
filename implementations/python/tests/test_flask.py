"""Tests for Flask integration."""

import numpy as np
import pytest

from flask import Flask
from membrane.flask import membrane_response, enable_shared_memory
from membrane.wire import decode, MIME_TYPE


@pytest.fixture
def app():
    app = Flask(__name__)

    @app.route("/array")
    @membrane_response
    def get_array():
        return np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)

    @app.route("/text")
    @membrane_response
    def get_text():
        return "plain text"

    return app


@pytest.fixture
def client(app):
    return app.test_client()


def test_membrane_response(client):
    resp = client.get("/array")
    assert resp.status_code == 200
    assert resp.content_type == MIME_TYPE

    arr, shape = decode(resp.data)
    assert shape == (2, 2)
    np.testing.assert_array_equal(arr, [[1.0, 2.0], [3.0, 4.0]])


def test_non_array_passthrough(client):
    resp = client.get("/text")
    assert resp.status_code == 200
    assert b"plain text" in resp.data


def test_coop_coep_headers_default():
    app = Flask(__name__)
    enable_shared_memory(app)

    @app.route("/test")
    def index():
        return "ok"

    with app.test_client() as client:
        resp = client.get("/test")
        assert resp.headers["Cross-Origin-Opener-Policy"] == "same-origin"
        assert resp.headers["Cross-Origin-Embedder-Policy"] == "credentialless"


def test_coop_coep_headers_strict():
    app = Flask(__name__)
    enable_shared_memory(app, strict=True)

    @app.route("/test")
    def index():
        return "ok"

    with app.test_client() as client:
        resp = client.get("/test")
        assert resp.headers["Cross-Origin-Opener-Policy"] == "same-origin"
        assert resp.headers["Cross-Origin-Embedder-Policy"] == "require-corp"
