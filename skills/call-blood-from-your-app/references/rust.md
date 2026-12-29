# Rust

On Linux and Apple silicon Macs, link the static library from a build script. On Windows and Intel Macs there is no static
library; see the end of this file.

Put the wrapper behind a Cargo feature, so the app still builds on a machine without Blood:

```toml
[features]
blood = []
```

## `build.rs`

```rust
use std::{env, path::PathBuf, process::Command};

fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=blood/mylib");
    println!("cargo:rerun-if-env-changed=BLOOD_CPU");
    if env::var_os("CARGO_FEATURE_BLOOD").is_none() {
        return;
    }
    let os = env::var("CARGO_CFG_TARGET_OS").unwrap();
    let arch = env::var("CARGO_CFG_TARGET_ARCH").unwrap();
    if os == "windows" || (os == "macos" && arch == "x86_64") {
        return; // no static library here; the app loads the shared one at run time
    }
    let target = env::var("TARGET").unwrap();
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let status = Command::new("blood")
        .current_dir("blood/mylib")
        .args(["build", "mylib", "--release", "--emit", "staticlib", "--rt-prefix", "mylib"])
        .args(["--target", target.as_str()])
        .arg("--emit-header")
        .arg(out.join("mylib.h"))
        .arg("-o")
        .arg(out.join("libmylib.a"))
        .status()
        .expect("cannot run `blood`; install it or build without the `blood` feature");
    assert!(status.success(), "`blood build` failed: {status}");
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=mylib");
    if os == "linux" {
        println!("cargo:rustc-link-lib=m");
    }
}
```

The Blood package is in `blood/mylib` here. For the systems with a static library, Blood accepts Rust's target names.

## `src/blood.rs`

```rust
use std::ffi::{c_char, CStr};
use std::fmt;
use std::sync::atomic::{AtomicU64, Ordering};

const ABI_VERSION: u32 = 1;
pub static CALLS: AtomicU64 = AtomicU64::new(0);

unsafe extern "C" {
    fn mylib_abi_version() -> u32;
    fn mylib_transform(
        data: *const u8, data_len: usize,
        offsets: *const u64, offsets_len: usize,
        out: *mut u8, out_len: usize,
        out_offsets: *mut u64, out_offsets_len: usize,
        needed: *mut u64,
    ) -> i32;
    fn mylib_last_trap_code() -> i32;
    fn mylib_last_trap_msg() -> *const c_char;
}

#[derive(Debug)]
pub enum BloodError {
    Unavailable(String),
    Trap { code: i32, message: String },
    Refused(i32),
    BadStatus(i32),
    TooLarge(u64),
}

impl fmt::Display for BloodError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Unavailable(why) => write!(f, "Blood is not available: {why}"),
            Self::Trap { code, message } => write!(f, "Blood trap {code}: {message}"),
            Self::Refused(status) => write!(f, "Blood refused the input, status {status}"),
            Self::BadStatus(status) => write!(f, "unexpected Blood status {status}"),
            Self::TooLarge(bytes) => write!(f, "Blood asked for {bytes} bytes"),
        }
    }
}

impl std::error::Error for BloodError {}

/// Call on the same thread, straight after a call into the library.
fn check_trap() -> Result<(), BloodError> {
    // SAFETY: takes no arguments; the text is copied before the next call.
    let code = unsafe { mylib_last_trap_code() };
    if code == 0 {
        return Ok(());
    }
    let text = unsafe { mylib_last_trap_msg() };
    let message = if text.is_null() {
        String::new()
    } else {
        unsafe { CStr::from_ptr(text) }.to_string_lossy().into_owned()
    };
    Err(BloodError::Trap { code, message })
}

pub fn check() -> Result<(), BloodError> {
    // SAFETY: takes no arguments and touches no caller memory.
    let found = unsafe { mylib_abi_version() };
    check_trap()?;
    if found == ABI_VERSION {
        Ok(())
    } else {
        Err(BloodError::Unavailable(format!("version {found}, expected {ABI_VERSION}")))
    }
}

/// One crossing. Returns the status and the size needed.
fn raw_transform(
    data: &[u8], offsets: &[u64], out: &mut [u8], out_offsets: &mut [u64],
) -> Result<(i32, u64), BloodError> {
    let mut needed = 0u64;
    CALLS.fetch_add(1, Ordering::Relaxed);
    // SAFETY: every pointer is valid for its length, the `&mut` buffers overlap nothing,
    // and Blood keeps no address after the call.
    let status = unsafe {
        mylib_transform(
            data.as_ptr(), data.len(), offsets.as_ptr(), offsets.len(),
            out.as_mut_ptr(), out.len(), out_offsets.as_mut_ptr(), out_offsets.len(), &mut needed,
        )
    };
    check_trap()?;
    Ok((status, needed))
}

pub fn transform<T: AsRef<[u8]>>(items: &[T]) -> Result<Vec<Vec<u8>>, BloodError> {
    let mut data = Vec::new();
    let mut offsets = vec![0u64];
    for item in items {
        data.extend_from_slice(item.as_ref());
        offsets.push(data.len() as u64);
    }
    let mut out = vec![0u8; data.len()];
    let mut ends = vec![0u64; offsets.len()];
    let (mut status, needed) = raw_transform(&data, &offsets, &mut out, &mut ends)?;
    if status == 2 {
        let size = usize::try_from(needed).map_err(|_| BloodError::TooLarge(needed))?;
        out = vec![0u8; size];
        status = raw_transform(&data, &offsets, &mut out, &mut ends)?.0;
    }
    if status < 0 {
        return Err(BloodError::Refused(status));
    }
    if status != 1 {
        return Err(BloodError::BadStatus(status));
    }
    Ok(ends.windows(2).map(|w| out[w[0] as usize..w[1] as usize].to_vec()).collect())
}
```

## The switch

```rust
#[cfg(feature = "blood")]
mod blood;

/// Call once at start. `Ok(true)` means: use Blood.
pub fn choose() -> Result<bool, String> {
    let mode = std::env::var("APP_BLOOD").unwrap_or_else(|_| "off".into());
    if mode == "off" {
        return Ok(false);
    }
    if mode != "auto" && mode != "require" {
        return Err(format!("APP_BLOOD must be off, auto or require, not {mode:?}"));
    }
    #[cfg(feature = "blood")]
    let ready = match blood::check() {
        Err(trap @ blood::BloodError::Trap { .. }) => return Err(trap.to_string()),
        other => other.map_err(|e| e.to_string()),
    };
    #[cfg(not(feature = "blood"))]
    let ready: Result<(), String> = Err("built without the `blood` feature".into());
    match ready {
        Ok(()) => Ok(true),
        Err(why) if mode == "auto" => {
            eprintln!("using the original code: {why}");
            Ok(false)
        }
        Err(why) => Err(why),
    }
}
```

Keep the answer in the app's state and branch on it in the one function that callers already use. There, run
the original on the batch after `BloodError::Refused`, and return any other error. Test with `cargo test` and with
`APP_BLOOD=require cargo test --features blood`.

## Rules

- `unsafe extern "C"` is required from the 2024 edition. An older compiler may want plain `extern "C"`.
- A `usize` is the C `size_t`. Never pass a Rust `&str`, `Vec`, tuple or `bool` slice by layout; pass pointer and length.
  A shared struct needs `#[repr(C)]` and a test of `size_of` and each `offset_of!` against the header.
- A panic must not unwind into Blood. In a callback, use `catch_unwind` and return a status.
- Do not hold `.await` between the call and the trap read; the task can resume on another thread. Run long calls in the
  runtime's blocking pool.
- The linked library has no "missing file" case at start. For check 5, build without the feature.

## Windows and Intel Mac

Load the shared library at run time, so that the app starts without it. Declare the same signatures as
`unsafe extern "C" fn` pointer types, load by absolute path from `std::env::current_exe()`, resolve all four names, and
keep the handle for the life of the process. `dlopen` and `LoadLibraryExW` are in [c.md](c.md); a loader crate the app
already uses is fine, as long as it never unloads.

Linking to the import library that Blood writes beside a `.dll` (`cargo:rustc-link-lib=dylib=mylib`) also works, but the
app then does not start when the `.dll` is missing. Do that only if the person gives up the fallback for a missing file.
