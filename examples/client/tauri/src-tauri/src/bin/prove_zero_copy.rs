/// Standalone CLI proof that membrane shared memory is zero-copy.
///
/// Usage:
///   1. Start the server:  python ../../server/flask_server.py
///   2. Run this binary:   cargo run --features cli --bin prove-zero-copy
///
/// Opens a shared memory region created by the Flask server, reads f32
/// values, asks the server to mutate in-place, then re-reads the SAME
/// mapped memory. If values changed, zero-copy is proven.

// Include the shm module from the parent crate's src directory
#[path = "../src/shm.rs"]
mod shm;

fn main() {
    println!("=== Membrane Zero-Copy Proof (Rust) ===\n");

    // 1. Reset to known state
    println!("1. Resetting shared memory to [1.0, 2.0, ..., 1024.0]");
    let resp = ureq::post("http://localhost:5000/api/reset").call();
    match resp {
        Ok(_) => {}
        Err(e) => {
            eprintln!("Error: {e}");
            eprintln!("Is the server running?  python ../../server/flask_server.py");
            std::process::exit(1);
        }
    }

    // 2. Get shm descriptor
    println!("2. Fetching shm descriptor from server...");
    let desc: serde_json::Value = ureq::get("http://localhost:5000/api/data")
        .call()
        .expect("Failed to fetch descriptor")
        .into_json()
        .expect("Failed to parse JSON");

    let name = desc["name"].as_str().expect("missing name");
    let size = desc["size"].as_u64().expect("missing size") as usize;
    let offset = desc["offset"].as_u64().expect("missing offset") as usize;
    let shape: Vec<u64> = desc["shape"]
        .as_array()
        .expect("missing shape")
        .iter()
        .map(|v| v.as_u64().unwrap())
        .collect();
    let n_elements: usize = shape.iter().product::<u64>() as usize;

    println!("   name:  {name}");
    println!("   size:  {size} bytes");
    println!("   dtype: 7 (float32)");
    println!("   shape: {shape:?}");

    // 3. Open shared memory — zero-copy
    println!("\n3. Opening shared memory via mmap (zero-copy)...");
    let ptr = unsafe { shm::open_shm(name, size) }.expect("Failed to open shared memory");
    println!("   Mapped {size} bytes at {ptr:?}");

    // 4. Create slice and read
    let slice: &[f32] = unsafe {
        std::slice::from_raw_parts(ptr.add(offset) as *const f32, n_elements)
    };

    let before: Vec<f32> = slice[..10].to_vec();
    println!(
        "\n4. Initial read (first 10): [{}]",
        before
            .iter()
            .map(|v| format!("{v:.1}"))
            .collect::<Vec<_>>()
            .join(", ")
    );

    // 5. Server mutates in-place
    println!("\n5. POST /api/mutate — server doubles all values in-place...");
    let mutate_resp: serde_json::Value = ureq::post("http://localhost:5000/api/mutate")
        .call()
        .expect("Failed to mutate")
        .into_json()
        .expect("Failed to parse JSON");
    let sample = &mutate_resp["sample"];
    println!("   Server confirms: {sample}");

    // 6. Re-read the SAME slice — no re-open, no re-fetch
    let after: Vec<f32> = slice[..10].to_vec();
    println!(
        "\n6. Re-read SAME slice (first 10): [{}]",
        after
            .iter()
            .map(|v| format!("{v:.1}"))
            .collect::<Vec<_>>()
            .join(", ")
    );

    // 7. Verdict
    println!("\n{}", "=".repeat(50));
    if before != after {
        println!("PASS — ZERO-COPY VERIFIED");
        println!();
        println!("The &[f32] slice was never re-created.");
        println!("Values changed because the slice points to the same");
        println!("mmap'd pages that the Python server mutated.");
        println!("No memcpy anywhere in the pipeline.");
    } else {
        println!("FAIL — values did not change. Buffer was copied.");
        std::process::exit(1);
    }
}
