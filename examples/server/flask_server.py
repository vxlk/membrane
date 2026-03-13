"""Unified Flask server — HTTP binary endpoints + shared memory endpoints.

Combines the HTTP binary demo (random arrays) with the zero-copy shared
memory demo (named shm region that clients can open and observe mutations).

Usage:
    python flask_server.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "implementations", "python"))

import mmap
import numpy as np
from flask import Flask, jsonify

from membrane.flask import membrane_response, enable_shared_memory

app = Flask(__name__)
enable_shared_memory(app)

# ---------- shared memory state ----------

SHM_TAG = "membrane_electron_demo"
SHM_SIZE = 1024 * 4  # 1024 float32 elements = 4096 bytes
shm_mmap = None
shm_descriptor = None


def init_shm():
    global shm_mmap, shm_descriptor

    # Create a named shared memory region
    if os.name == "nt":
        shm_mmap = mmap.mmap(-1, SHM_SIZE, tagname=SHM_TAG)
    else:
        shm_path = f"/dev/shm/{SHM_TAG}"
        fd = os.open(shm_path, os.O_CREAT | os.O_RDWR, 0o600)
        os.ftruncate(fd, SHM_SIZE)
        shm_mmap = mmap.mmap(fd, SHM_SIZE)
        os.close(fd)

    # Write initial data: [1.0, 2.0, 3.0, ..., 1024.0]
    arr = np.arange(1, 1025, dtype=np.float32)
    shm_mmap.seek(0)
    shm_mmap.write(arr.tobytes())

    shm_descriptor = {
        "shm": True,
        "name": f"/{SHM_TAG}",
        "offset": 0,
        "size": SHM_SIZE,
        "dtype": 7,  # float32
        "shape": [1024],
    }


# ---------- browser demo page ----------


@app.route("/")
def index():
    return """
    <h1>Membrane Demo</h1>
    <button onclick="fetchPoints()">Fetch Points</button>
    <pre id="output"></pre>
    <script>
    async function fetchPoints() {
        const resp = await fetch('/api/points');
        const buf = await resp.arrayBuffer();
        const view = new DataView(buf);
        const dtype = view.getUint8(0);
        const ndim = view.getUint8(1);
        const shape = [];
        for (let i = 0; i < ndim; i++) {
            shape.push(view.getUint32(4 + i * 4, true));
        }
        const headerSize = 4 + ndim * 4;
        const data = new Float32Array(buf, headerSize);
        document.getElementById('output').textContent =
            `dtype=${dtype} shape=[${shape}] elements=${data.length}\\n` +
            `first 10: [${Array.from(data.slice(0, 10)).map(v => v.toFixed(3))}]`;
    }
    </script>
    """


# ---------- HTTP binary endpoints ----------


@app.route("/api/points")
@membrane_response
def get_points():
    return np.random.randn(100_000, 3).astype(np.float32)


@app.route("/api/image")
@membrane_response
def get_image():
    return np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)


# ---------- shared memory endpoints ----------


@app.route("/api/data")
def get_data():
    """Return the shm descriptor (no array data over the wire)."""
    return jsonify(shm_descriptor)


@app.route("/api/mutate", methods=["POST"])
def mutate():
    """Double every value in the shared memory region in-place."""
    shm_mmap.seek(0)
    raw = shm_mmap.read(SHM_SIZE)
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    arr *= 2.0
    shm_mmap.seek(0)
    shm_mmap.write(arr.tobytes())
    return jsonify({"status": "mutated", "sample": arr[:10].tolist()})


@app.route("/api/reset", methods=["POST"])
def reset():
    """Reset the shared memory to [1.0, 2.0, ..., 1024.0]."""
    arr = np.arange(1, 1025, dtype=np.float32)
    shm_mmap.seek(0)
    shm_mmap.write(arr.tobytes())
    return jsonify({"status": "reset", "sample": arr[:10].tolist()})


@app.route("/api/read")
def read():
    """Read current values from shared memory (server-side view)."""
    shm_mmap.seek(0)
    raw = shm_mmap.read(SHM_SIZE)
    arr = np.frombuffer(raw, dtype=np.float32)
    return jsonify({"sample": arr[:10].tolist(), "total": len(arr)})


init_shm()

if __name__ == "__main__":
    print(f"Shared memory region: {SHM_TAG} ({SHM_SIZE} bytes)")
    print("Endpoints:")
    print("  GET  /           - browser demo page")
    print("  GET  /api/points - 100k random float32 points (HTTP binary)")
    print("  GET  /api/image  - 256x256 random uint8 image (HTTP binary)")
    print("  GET  /api/data   - shm descriptor")
    print("  POST /api/mutate - double all values in-place")
    print("  POST /api/reset  - reset to [1..1024]")
    print("  GET  /api/read   - server-side read")
    app.run(debug=False, port=5000)
