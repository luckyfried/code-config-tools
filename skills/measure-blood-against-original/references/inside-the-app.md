# Functions called from an app, and interpreted originals

## Why one measurement is not enough

An app that calls a Blood function pays for more than the function: turning its values into bytes, crossing into the library, copying the result back, and freeing it. For a short function that can cost more than the work. A function that wins alone can lose inside the app. Measure and report both.

| Measurement | What it holds |
|---|---|
| **Alone** | The function in a small command-line program, in its own language, on each side |
| **In the app** | The app's real call site, first with the original, then with the Blood version, conversion and freeing included |
| **Empty call** | A Blood function that takes the same arguments and returns at once, called from the app: the raw call, with no conversion. This is the cost of the boundary |
| **Whole action** | The thing a person waits for, such as opening a file, with each version, at a small, a typical and a large size. Report the size below which the app gets slower |

## Alone

Write one small program a side. Each reads the same input file, calls the function N times, and prints N and a digest of the results. N is an argument with the same value on both sides, large enough that a run takes well over 5 ms. Feed each call's result into the digest so the compiler cannot drop the work. `x.black_box()` in Blood and `std::hint::black_box` in Rust help with values you do not print; both are hints, so keep the digest.

Then follow steps 2 to 5 of the skill with `bbench`.

## In the app

1. Use the release build of the app, and the Blood library exactly as the app loads it, built with the same CPU and overflow settings as in the alone test.
2. Keep the original function in the app for the test, behind a switch, so both can run in one process on the same data.
3. Take real arguments from the app. Check that both versions return the same bytes for all of them before timing.
4. Start the clock before the app's values are converted and stop it after the result is back in the app's own form and the library's memory is freed.
5. Use a clock that never goes backwards:

   | App | Clock |
   |---|---|
   | Python | `time.perf_counter_ns()` |
   | Node.js | `process.hrtime.bigint()` |
   | Rust | `std::time::Instant` |
   | Go | the difference of two `time.Now()` values |
   | C on macOS and Linux | `clock_gettime` with `CLOCK_MONOTONIC` |
   | C on Windows | `QueryPerformanceCounter` |

6. If one call is very short, time a batch, so that a sample lasts at least 1 ms. Use the same batch size on both sides and state it.
7. Warm up both versions and discard those samples. Then take at least 20 samples a side in the order original, Blood, Blood, original, and repeat.
8. Write one JSON object a line, two lines a round, one for each version:

   ```json
   {"name":"original","round":0,"wall_ns":1200000,"exit_code":0,"digest":"<64 hex digits>"}
   {"name":"blood","round":0,"wall_ns":1100000,"exit_code":0,"digest":"<64 hex digits>"}
   ```

   These times only show the form. Write the rows in the order they ran. `digest` is the SHA-256 of the result, worked out after the clock stops.
9. Let the same tool judge them, so the same rule decides both tests:

   ```sh
   ./bbench --ingest-jsonl samples.jsonl --verify-hash sha256 --json in-app.json --markdown in-app.md
   ```

   Both names need the same set of rounds, with none repeated. `bbench` refuses the file otherwise. Read the exact fields in `apps/bbench/README.md` for your version.

Restart the app and repeat the whole set at least three times. One process can be lucky or unlucky with memory layout. If the runs reach different verdicts, report "no measurable difference".

If the app starts the Blood program as a separate process, each call includes starting it. Time it that way too.

## Reading the two results

| Alone | In the app | Say |
|---|---|---|
| Faster | Faster | Faster in both, with both ratios. Lead with the in-app one |
| Faster | No measurable difference, or slower | "Faster alone, but not in the app", with the empty-call cost |
| Slower | Slower | Slower. |
| Any | Faster, but the whole action did not change | Say that a person will not notice it |

When the boundary is the problem, pass more work in each call or pass one flat byte buffer instead of many small values. Then measure again as a new pair.

## Interpreted originals: Python and TypeScript

Call it what it is: **compiled Blood against interpreted Python**, or **against JavaScript run by an engine that compiles while it runs**. The result says little about Blood against another compiled language. Write that sentence next to the number.

- **Versions.** Record `python3 --version` or `node --version`, where the runtime came from, and its processor type. An emulated runtime on a different processor type is not a fair rival. For Python, record whether it was built with the experimental JIT or without the global lock. For TypeScript, record the compiler or bundler version and time the JavaScript that ships, not a development server.
- **CPU target.** The runtime is its maker's own build, so you cannot set its CPU. Write "runtime as published". Do not leave the line out.
- **Numbers.** Python integers grow and never overflow. JavaScript numbers are floating point and are exact for whole numbers only up to 2^53 - 1. Test inputs near those edges when you compare outputs, and state Blood's overflow state.
- **Compiled packages.** If the Python or JavaScript program spends its time in a compiled package, you are comparing Blood with that package. Say which one, and its version.
- **Warm-up.** Report two cases. *Cold*: a new process for each run, start-up included, which is what a command-line user gets. Time a program that does nothing in each runtime too, so the reader can see how much is start-up. *Warm*: one long process, first samples discarded, which is what a server or an open app gets.
- **How much warm-up.** A JavaScript engine starts by interpreting and compiles busy code later. Run blocks of samples until the medians of three blocks in a row are within 2% of each other. Discard everything before them. Report how many calls that took, and give the Blood side the same number.
- **Garbage collection.** Leave it on, as in real use. Python's `timeit` turns it off while timing, and its advice is to look at the lowest value. Neither fits this report: turn collection back on in the setup, and report the median.
