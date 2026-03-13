// Tauri zero-copy shared memory demo.
//
// Opens a named shared memory region created by the Python Flask server,
// reads typed array data directly from the mapped pages, and re-reads
// after server-side mutation to prove zero-copy.

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod shm;

use std::sync::Mutex;
use tauri::State;

/// Holds the mapped shared memory pointer across commands.
struct ShmState {
    /// (pointer, size) of the mapped region, or None if not yet opened.
    mapping: Mutex<Option<(*mut u8, usize)>>,
}

// Safety: The pointer is obtained from OS mmap and lives for the process lifetime.
// Access is serialized through the Mutex.
unsafe impl Send for ShmState {}
unsafe impl Sync for ShmState {}

impl Default for ShmState {
    fn default() -> Self {
        Self {
            mapping: Mutex::new(None),
        }
    }
}

/// Read f32 values from a raw pointer at the given offset.
fn read_f32_values(ptr: *mut u8, offset: usize, count: usize, max_preview: usize) -> Vec<f32> {
    let n = count.min(max_preview);
    let mut values = Vec::with_capacity(n);
    unsafe {
        let base = ptr.add(offset) as *const f32;
        for i in 0..n {
            values.push(*base.add(i));
        }
    }
    values
}

#[tauri::command]
fn open_shm(
    name: String,
    size: usize,
    offset: usize,
    dtype: u8,
    shape: Vec<usize>,
    state: State<'_, ShmState>,
) -> Result<serde_json::Value, String> {
    let ptr = unsafe { shm::open_shm(&name, size)? };

    // Store the mapping
    let mut guard = state.mapping.lock().map_err(|e| e.to_string())?;
    *guard = Some((ptr, size));

    // Calculate element count
    let n_elements: usize = shape.iter().product();

    // For now we only preview f32 (dtype 7), but the mapping works for any type
    let preview = if dtype == 7 {
        read_f32_values(ptr, offset, n_elements, 20)
    } else {
        vec![]
    };

    Ok(serde_json::json!({
        "values": preview,
        "shape": shape,
        "total": n_elements,
        "bufferSize": size,
    }))
}

#[tauri::command]
fn read_shm(
    offset: usize,
    dtype: u8,
    shape: Vec<usize>,
    state: State<'_, ShmState>,
) -> Result<serde_json::Value, String> {
    let guard = state.mapping.lock().map_err(|e| e.to_string())?;
    let (ptr, _size) = guard.ok_or("Shared memory not opened yet. Call open_shm first.")?;

    let n_elements: usize = shape.iter().product();

    let preview = if dtype == 7 {
        read_f32_values(ptr, offset, n_elements, 20)
    } else {
        vec![]
    };

    Ok(serde_json::json!({
        "values": preview,
        "total": n_elements,
    }))
}

fn main() {
    tauri::Builder::default()
        .manage(ShmState::default())
        .invoke_handler(tauri::generate_handler![open_shm, read_shm])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
