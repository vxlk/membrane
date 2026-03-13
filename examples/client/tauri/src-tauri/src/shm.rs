/// Platform-specific shared memory opening.
///
/// Opens an existing named shared memory region and returns a raw pointer
/// to the mapped memory. Same approach as the C native addon (shm_addon.c)
/// but in safe-ish Rust.

/// Open a named shared memory region and return a pointer to the mapped memory.
///
/// # Safety
/// The returned pointer is valid for `size` bytes as long as the shared memory
/// region exists. The caller must ensure the region outlives any reads.
pub unsafe fn open_shm(name: &str, size: usize) -> Result<*mut u8, String> {
    #[cfg(windows)]
    {
        open_shm_windows(name, size)
    }
    #[cfg(unix)]
    {
        open_shm_unix(name, size)
    }
}

#[cfg(windows)]
fn open_shm_windows(name: &str, size: usize) -> Result<*mut u8, String> {
    use std::ffi::CString;
    use windows_sys::Win32::Foundation::CloseHandle;
    use windows_sys::Win32::System::Memory::{
        MapViewOfFile, OpenFileMappingA, FILE_MAP_READ, FILE_MAP_WRITE,
    };

    // Strip leading '/' — Windows named objects don't use it
    let tag = name.strip_prefix('/').unwrap_or(name);
    let c_tag = CString::new(tag).map_err(|e| format!("Invalid name: {e}"))?;

    unsafe {
        let handle = OpenFileMappingA(
            FILE_MAP_READ | FILE_MAP_WRITE,
            0, // bInheritHandle = FALSE
            c_tag.as_ptr() as *const u8,
        );
        if handle == 0 {
            return Err(format!(
                "OpenFileMappingA failed for '{}' (error {})",
                tag,
                std::io::Error::last_os_error()
            ));
        }

        let ptr = MapViewOfFile(handle, FILE_MAP_READ | FILE_MAP_WRITE, 0, 0, size);
        if ptr.is_null() {
            CloseHandle(handle);
            return Err(format!(
                "MapViewOfFile failed (error {})",
                std::io::Error::last_os_error()
            ));
        }

        // Note: We intentionally do NOT close the handle here.
        // The mapping stays alive for the lifetime of the process.
        // In a production app you'd track and clean up handles.

        Ok(ptr as *mut u8)
    }
}

#[cfg(unix)]
fn open_shm_unix(name: &str, size: usize) -> Result<*mut u8, String> {
    use std::ffi::CString;

    let c_name = CString::new(name).map_err(|e| format!("Invalid name: {e}"))?;

    unsafe {
        let fd = libc::shm_open(c_name.as_ptr(), libc::O_RDWR, 0);
        if fd == -1 {
            return Err(format!(
                "shm_open failed for '{}' (error {})",
                name,
                std::io::Error::last_os_error()
            ));
        }

        let ptr = libc::mmap(
            std::ptr::null_mut(),
            size,
            libc::PROT_READ | libc::PROT_WRITE,
            libc::MAP_SHARED,
            fd,
            0,
        );
        libc::close(fd);

        if ptr == libc::MAP_FAILED {
            return Err(format!(
                "mmap failed (error {})",
                std::io::Error::last_os_error()
            ));
        }

        Ok(ptr as *mut u8)
    }
}
