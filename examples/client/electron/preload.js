/**
 * Preload script — bridges the native shm addon and the renderer.
 *
 * Keeps the ArrayBuffer alive in this scope. The renderer calls
 * readBuffer() to re-read values from the SAME buffer (no re-open,
 * no re-fetch). If the Python server mutates shared memory in-place,
 * readBuffer() returns the new values — proving zero-copy.
 */

const { contextBridge } = require("electron");
const path = require("path");

// Load the native addon (built with node-gyp in ./native)
const addon = require(
  path.join(__dirname, "native", "build", "Release", "shm_addon")
);

const BASE = "http://localhost:5000";

// State kept in preload scope — not cloned by contextBridge
let currentBuffer = null;
let currentDescriptor = null;
let currentView = null;

contextBridge.exposeInMainWorld("membrane", {
  /**
   * Fetch the shm descriptor from the server and open the shared memory
   * region via the native addon. Returns the first 20 values.
   */
  async openSharedMemory() {
    const resp = await fetch(`${BASE}/api/data`);
    currentDescriptor = await resp.json();

    // Open shared memory — this is the zero-copy call.
    // The returned ArrayBuffer IS the mmap'd region, no memcpy.
    currentBuffer = addon.openSharedMemory(
      currentDescriptor.name,
      currentDescriptor.size
    );

    const nElements = currentDescriptor.shape.reduce((a, b) => a * b, 1);
    currentView = new Float32Array(
      currentBuffer,
      currentDescriptor.offset,
      nElements
    );

    return {
      values: Array.from(currentView.slice(0, 20)),
      shape: currentDescriptor.shape,
      total: currentView.length,
      bufferByteLength: currentBuffer.byteLength,
    };
  },

  /**
   * Re-read values from the SAME ArrayBuffer that was opened earlier.
   * No new shm open, no new fetch. If values differ from the initial
   * read, the buffer is backed by shared memory (zero-copy proved).
   */
  readBuffer() {
    if (!currentView) return null;
    return Array.from(currentView.slice(0, 20));
  },

  /**
   * Tell the server to double all values in shared memory.
   */
  async mutateOnServer() {
    const resp = await fetch(`${BASE}/api/mutate`, { method: "POST" });
    return resp.json();
  },

  /**
   * Reset shared memory to original values.
   */
  async resetOnServer() {
    const resp = await fetch(`${BASE}/api/reset`, { method: "POST" });
    return resp.json();
  },
});
