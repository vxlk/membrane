/**
 * Standalone proof that membrane shared memory is zero-copy.
 *
 * Usage:
 *   1. Start the server:  python ../../server/flask_server.py
 *   2. Run this script:   node prove_zero_copy.js
 *
 * The script opens a shared memory region via the native addon, reads
 * values, tells the server to mutate in-place, then re-reads the SAME
 * TypedArray view. If values changed, the buffer is backed by shared
 * memory with no copies.
 */

const path = require("path");
const http = require("http");

// Load the native shm addon
const addonPath = path.join(
  __dirname, "native", "build", "Release", "shm_addon"
);
const addon = require(addonPath);

// ---- helpers ----

function httpGet(url) {
  return new Promise((resolve, reject) => {
    http.get(url, (res) => {
      let data = "";
      res.on("data", (chunk) => (data += chunk));
      res.on("end", () => resolve(JSON.parse(data)));
    }).on("error", reject);
  });
}

function httpPost(url) {
  return new Promise((resolve, reject) => {
    const req = http.request(url, { method: "POST" }, (res) => {
      let data = "";
      res.on("data", (chunk) => (data += chunk));
      res.on("end", () => resolve(JSON.parse(data)));
    });
    req.on("error", reject);
    req.end();
  });
}

function fmt(arr, n) {
  return "[" + Array.from(arr.slice(0, n)).map((v) => v.toFixed(1)).join(", ") + "]";
}

// ---- main ----

async function main() {
  console.log("=== Membrane Zero-Copy Proof ===\n");

  // 1. Reset to known state
  console.log("1. Resetting shared memory to [1.0, 2.0, ..., 1024.0]");
  await httpPost("http://localhost:5000/api/reset");

  // 2. Get shm descriptor
  console.log("2. Fetching shm descriptor from server...");
  const desc = await httpGet("http://localhost:5000/api/data");
  console.log(`   name:  ${desc.name}`);
  console.log(`   size:  ${desc.size} bytes`);
  console.log(`   dtype: ${desc.dtype} (float32)`);
  console.log(`   shape: [${desc.shape}]`);

  // 3. Open shared memory — zero-copy
  console.log("\n3. Opening shared memory via native addon (zero-copy)...");
  const buffer = addon.openSharedMemory(desc.name, desc.size);
  console.log(`   ArrayBuffer byteLength: ${buffer.byteLength}`);

  // 4. Create view and read
  const nElements = desc.shape.reduce((a, b) => a * b, 1);
  const view = new Float32Array(buffer, desc.offset, nElements);
  const before = fmt(view, 10);
  console.log(`\n4. Initial read (first 10): ${before}`);

  // 5. Server mutates in-place
  console.log("\n5. POST /api/mutate — server doubles all values in-place...");
  const result = await httpPost("http://localhost:5000/api/mutate");
  console.log(`   Server confirms: ${JSON.stringify(result.sample.slice(0, 5))}...`);

  // 6. Re-read the SAME view — no re-open, no re-fetch
  const after = fmt(view, 10);
  console.log(`\n6. Re-read SAME TypedArray (first 10): ${after}`);

  // 7. Verdict
  console.log("\n" + "=".repeat(50));
  const changed = before !== after;
  if (changed) {
    console.log("PASS — ZERO-COPY VERIFIED");
    console.log("");
    console.log("The Float32Array view was never re-created.");
    console.log("Values changed because the ArrayBuffer is backed by");
    console.log("the same mmap'd pages that the Python server mutated.");
    console.log("No memcpy anywhere in the pipeline.");
  } else {
    console.log("FAIL — values did not change. Buffer was copied.");
    process.exitCode = 1;
  }
}

main().catch((err) => {
  console.error("Error:", err.message);
  console.error("Is the server running?  python ../../server/flask_server.py");
  process.exitCode = 1;
});
