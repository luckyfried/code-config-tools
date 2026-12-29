---
name: call-blood-from-your-app
description: "Connects a compiled Blood function to an existing Python, Go, Rust, C or Node.js app: exports it, builds the right library, wraps it so traps become errors, and keeps the original code behind a switch. Use when a function has been ported to Blood and the real app now needs to call it."
---

# Call Blood from your app

Put one Blood function, or a small set, behind a thin wrapper in the app. The app keeps its own function name and its
original code. The wrapper turns arguments into flat buffers, calls Blood, checks for a trap, and turns the result back.

Written against Blood 0.0.25. Blood is pre-alpha and changes often. Run `blood --version`, then read `blood guide ffi`.
Where the installed guide disagrees with this skill, follow the guide.

## Order of work

1. Find the call sites, the app's tests, and the systems the app ships to. Apps often call the slow function once per
   item. Plan to gather items into batches there: one item per call can be slower than the original.
2. Pick the library type for each system.
3. Export one batch function from Blood and build it with its header.
4. Write the wrapper from the file for the app's language:
   [Python](references/python.md), [Go](references/go.md), [Rust](references/rust.md), [C](references/c.md),
   [Node.js](references/node.md).
5. Prove the port gives the original's answers on real inputs.
6. Run the five checks below. Switch callers only when they pass.

## Pick the library type

| System | Shared (`--emit cdylib`) | Static (`--emit staticlib`) |
|---|---|---|
| Linux x64 or arm64, glibc | yes, `.so` | yes, `.a` |
| Linux, musl | **no** | yes |
| macOS, Apple silicon | yes, `.dylib` | yes |
| macOS, Intel | yes, built from another machine | **no** |
| Windows x64 (experimental), arm64 (built from another machine) | yes, `.dll` | **no** |
| WebAssembly (`wasm32-unknown-unknown`, `wasm32-wasip1`) | yes, `.wasm` | **no** |

- Never use `--emit dylib` here. It is for Blood's own hot reload.
- A package that sets `libs`, `lib_dirs`, `frameworks` or `ld_flags` for the target, or depends on one that does, cannot
  become a static library. Use a shared one.
- Load a shared library while the app runs, by absolute path. An app *linked* to a shared library does not start when
  the file is missing, so it can never fall back.
- The Python wrapper here needs a shared library, so it does not work on musl. Say so, and keep the original there.
- Node can use WebAssembly on every system, or a native library. See the Node file.

```sh
blood build mylib --release --emit cdylib --rt-prefix mylib --emit-header mylib.h -o libmylib.so
blood build mylib --release --emit staticlib --rt-prefix mylib --emit-header mylib.h -o libmylib.a
blood build mylib --release --target wasm32-unknown-unknown --emit cdylib -o mylib.wasm
```

Use `libmylib.dylib` on macOS and `mylib.dll` on Windows. WebAssembly builds need `wasm-ld`.

`--rt-prefix mylib` renames the runtime functions, for example to `mylib_last_trap_code`. Always set it: with the default
names, two static Blood libraries do not link in one app, and two shared ones confuse each other's trap codes.

**Older processors.** By default an x64 build needs AVX2 (`x86-64-v3`), and a Linux arm64 build needs Armv8.2 features.
If the app runs on machines you do not control, build with `BLOOD_CPU=generic`. Never ship a `native` build. Also build
on, or for, the oldest Linux C library and macOS version the app supports.

## Export one batch function

List the names in `package.blood`: `ffi: Ffi { symbols: ["mylib_*"] }`. An export cannot be generic and cannot have
`fails`. Keep the ported function as a plain `fn` and export a batch around it:

```blood
/// Raise this when a signature, status or meaning changes.
@export("mylib_abi_version")
pub fn abi_version() -> u32 { 1 }

/// Item i is data[offsets[i]..offsets[i + 1]]. `out` and `out_offsets` use the same form.
/// 1: done. 2: `out` is too small; `needed` says how many bytes. Negative: the input was refused.
/// 0 is never returned on purpose, because a trap returns 0.
@export("mylib_transform")
pub fn transform(
    data: [u8],
    offsets: [u64],
    mut out: [u8],
    mut out_offsets: [u64],
    mut needed: u64,
) -> i32 {
    let result: Vec<u8> = []
    out_offsets[0] = 0
    for i in 0..offsets.len() - 1 {
        result.push_bytes(transform_one(data[offsets[i]..offsets[i + 1]]))
        out_offsets[i + 1] = result.len()
    }
    needed = result.len()
    if result.len() > out.len() { return 2 }
    let _ = std.slice.copy_bytes(mut out, result)
    1
}
```

This becomes the following C function. Compare it with the header Blood wrote, and trust the header:

```c
int32_t mylib_transform(const uint8_t *data, size_t data_len, const uint64_t *offsets, size_t offsets_len,
                        uint8_t *out, size_t out_len, uint64_t *out_offsets, size_t out_offsets_len, uint64_t *needed);
```

`n` items need `n + 1` offsets. An empty batch has offsets `[0]`. For fixed-size items, drop the offsets and pass a
numeric array. Catch expected failures in Blood and return a negative status for each; leave traps for bugs. When a batch
is refused, the app runs the original on that batch, so the original raises its own error at the right item.

## Rules at the boundary

**Traps.** In a native library, a trap ends the call and returns 0, or nothing. It does not raise anything.

- Right after every call, on the same operating system thread, read `mylib_last_trap_code()`. 0 means no trap. The next
  call overwrites it.
- Read it before you look at the result. Copy the text of `mylib_last_trap_msg()` before the next call.
- When it is not 0, raise an error and throw away the output buffer. It may be half written.
- A trap skips the rest of the call, including `defer`, and leaks the heap memory the call held. Treat repeated traps as
  a bug to fix, not as a way to report bad input.
- Some traps still end the whole program, such as one in a plain Blood `fn` that C calls as a callback.
- WebAssembly differs: the call throws `WebAssembly.RuntimeError`, and there is no trap code function.

**Memory.** The caller owns every buffer.

- Blood frees what a call allocated before it returns. Never return a pointer to it, and never free anything Blood made.
- Pass a buffer with a good upper bound. On status 2, retry once with exactly `needed`. A second 2 is an error. Asking
  for the size first with an empty buffer does all the work twice.
- A `mut` buffer must not overlap any other argument. Do not change an input while the call runs.
- `(NULL, 0)` is an empty slice. `NULL` with a length above 0 traps.

**Types.**

- Declare every width on both sides. A slice length is a `size_t` and counts elements, not bytes.
- Range-check numbers before narrowing them. Many callers wrap without an error.
- Pass text as UTF-8 bytes with a length. Blood traps on `str` that is not valid UTF-8, so take `[u8]` and return a
  status for bad text. Offsets count bytes, not characters. `CStr` stops at the first zero byte.
- Mark structs `@repr(C)`. Copy size and field offsets from the generated header, and compare the size in the caller.
  A plain parameter is `const S *`, `mut` is `S *`, `move` is by value.
- Pass a `bool` as 0 or 1.

**Threads.**

- Any thread can call a native library, several at once, with no set-up. Each call needs its own output buffer.
- Blood keeps some memory for each calling thread and frees it when the thread ends. `mylib_thread_leave()` frees it
  sooner; use it only between calls, never in a callback.
- A callback may call the library again. Read the trap code of that inner call before the callback returns. Never let an
  exception or panic pass through Blood.
- WebAssembly has one thread per instance.
- Keep the library loaded for the life of the app: no `dlclose`, no `FreeLibrary`. Blood holds memory for each calling
  thread, and its guide does not describe unloading, so treat it as unsupported.

## The switch

One setting, read once at start. Use the app's own settings if it has them.

| `APP_BLOOD` | Meaning |
|---|---|
| `off` | Original code. The library is not loaded |
| `auto` | Blood if it loads and its version matches. Otherwise the original, with one warning that says why |
| `require` | Blood, or a clear error with the reason, and the path where a library is loaded. Use it in tests |

- Start with `off` as the default. Let the person decide when to change it.
- Do not delete, move or rewrite the original.
- Apart from a refused batch, fall back only for a missing or mismatched library. A trap in `auto`, also at start, is
  still an error: hiding it would hide a bug.
- Count calls into Blood in the wrapper. Without that count, a test run that silently fell back looks like a pass.

## Same answers first

Before any caller changes, run the original and the Blood path on the same inputs and compare every output byte.

- Use real inputs from the app, plus: empty batch, one empty item, the largest real item, non-ASCII text, bad UTF-8,
  zero bytes, and the smallest and largest numbers.
- Compare errors too. Call the wrapper directly: it must refuse exactly the inputs the original refuses.
- For floating-point results, agree a tolerance with the person before the run. Do not pick one afterwards to pass.
- Report the number of inputs, the number that differ, and the first difference. Any difference stops the switch.

## Five checks

Write these as tests in the app and keep them.

**1. A trap becomes an error.** On one thread: a good call, a trapping call, then the same good call.

- Correct: the second raises the wrapper's trap error, in a native library with a code other than 0. The first and third
  give the original's exact answer. So does an empty item, and an empty batch gives an empty result.
- Wrong: the trapping call returns 0, an empty value or a part of the output.
- If no app input traps, call the raw function with offsets `[0, 5]` over 3 bytes. Also put a bad item last in a batch.
  Then repeat with a second thread making good calls: only the trapping thread may see an error.

**2. The caller owns the output.** Force the first buffer to 0 bytes, to one byte too few, and to exactly the right size.

- Correct: the first two give status 2 and the exact size, and one retry gives the original's bytes. The third succeeds in
  one call.
- Wrong: a cut-off result, an endless retry, or a read of memory Blood owned.
- Then make 1,000 calls, note the process memory, make 10,000 more and note it again. Correct: level. Wrong: growth
  near calls times buffer size. Leave trapping calls out, since those leak by design.

**3. Batches cross, not items.** Run one real job with N items and one with 10N, and read the call count.

- Correct: one call per chunk for an app that reads a stream; state the chunk size. Otherwise the same count for both, 1 or
  2 per job.
- Wrong: the count follows the number of items, or the data crosses as JSON or other text it was not already.
- Time three things on one machine, taking turns, several runs each: the Blood function alone, the whole job with `off`,
  and the whole job with `require`. Report all three with the job size, and the smallest job where Blood wins.
- If the function is faster alone but the job is not, say so. Look at conversion and call count before the Blood code.

**4. The app finds the library anywhere.** Package the app, copy it to another folder, rename the build folder, clear
`LD_LIBRARY_PATH` and `DYLD_LIBRARY_PATH`, change to an unrelated directory and start it with `require`.

- Correct: it starts, and the path the wrapper loaded is inside the copied app. A static build has no path to check.
- Wrong: "not found", or a path in the build folder.
- Do this on each system the app ships to. Name every system you could not try.

**5. The original is one switch away.** Run the app's own full test suite with `off` and with `require`.

- Correct: both pass. The call count is 0 with `off` and above 0 with `require`.
- Then remove the library (if it is static, build without it), and separately give the wrapper a wrong expected
  version. Correct: `auto` answers from the original with one warning; `require` fails with the reason, and
  with the path if the app loads a shared library. Wrong: a crash at start, or silence.

## Report

Give the person: the Blood version and target, files changed, how to switch, inputs compared and differences, the result
of each check, the three times, and what you did not test. Report a slower job or a failed check as plainly as a good one.
