---
name: measure-blood-against-original
description: "Measure a Blood program or function against the Rust, Go, C, TypeScript or Python original it replaces, for speed and for size, and write a report another person can rerun. Use after a port works and before saying it is faster, slower, smaller or larger. Not for finding slow lines inside one Blood program, and not for ranking languages."
---

# Measure Blood against the original

The result is a report with five properties. If one is missing, there is no result to announce:

1. **Same work.** Both sides gave the same output on the measured inputs before any timing, by the comparison in step 3.
2. **Same target.** Both build commands are shown, with the same CPU target and the same overflow-check state.
3. **Stable numbers.** Interleaved runs, at least 10 timed runs a side, median and spread. A difference the noise can hide is "no measurable difference".
4. **Size like for like.** Both files stripped the same way, plus everything else each needs to run.
5. **Reproducible.** Machine, system, versions, exact commands and inputs are written down.

Written against Blood 0.0.25. Blood changes weekly: run `blood --version` first, then `blood guide perf`. Where the installed guide and this skill disagree, follow the guide and say so in the report.

## 1. Decide what is compared

- Name the original and its version or commit. Measure the code that ships, not a rewrite of it made for the test.
- Read both sources. They must use the same algorithm, the same data types and the same number of threads. If the Blood side uses a better algorithm, either port that algorithm back to the original and measure that pair too, or report the gain as **an algorithm change, not a language difference**. Unless the original was also measured with that algorithm, the report's headline says "different algorithm".
- Choose at least three inputs: a small one, a typical one and a large one. Generate made-up input from a fixed seed. Record each file's byte count and SHA-256.
- If the port is a function an app calls, you need two measurements: the function alone, and the function called from inside the app. Read [references/inside-the-app.md](references/inside-the-app.md) before you build anything.
- If the original runs on Python or on a JavaScript runtime, read the interpreted section of that same file.

## 2. Build both sides alike

Read [references/match-builds.md](references/match-builds.md). It has the commands for rustc and cargo, go, clang and gcc on each kind of CPU. In short:

- Set the CPU on both sides, in the command. Blood's default on x86-64 is `x86-64-v3`, which allows AVX2. rustc, go, clang and gcc normally default to an older baseline, so two "default" builds are not the same target.
- Blood release builds keep integer overflow checks. Rust release builds drop them unless asked. Go wraps and has no switch. C has none unless you add them. Pick one state, checked or wrapping, and build both sides in it.
- Build Blood with a new, empty `--db` directory. Compiled objects may still come from Blood's per-user object cache.
- Use release builds on both sides, at the optimization level each one ships with, and write the level down.

For a Rust original on an x86-64 machine (`mytool` stands for your program):

```sh
BLOOD_CPU=x86-64-v3 blood build mytool.main --release --db ./fresh-db -o ./new/mytool
RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release --config profile.release.overflow-checks=true
```

If the shipped build of the original has different settings, measure that build as a second pair, labelled "as shipped". Never merge the two pairs into one number.

## 3. Prove both do the same work

Do this for every input, before any timing:

1. Run each side once. Save standard output, the exit code, and every file it writes. If a run changes its own starting state, such as a file it rewrites or a database, put the same throwaway starting state back before every run of either version, timed or not; in step 4, `bbench --prepare '<reset command>'` does this untimed before each run.
2. Compare the bytes: `cmp a b` on macOS and Linux, `fc.exe /b a b` on Windows. Exit code 0 means identical.
3. Check that both exit codes are the expected ones and that the output, printed or written to a file, is right for that input. Two programs that both fail also "match".
4. Record the SHA-256 of the shared output.

If anything differs, stop. Fix the port. An input that still differs stays in the report, marked as a mismatch with no result. Do not time it, and do not sort, round or trim output to make it match. The one exception is output whose order is documented as unspecified: sort the lines of both sides, pass `--verify-sort` to `bbench`, and say so.

A program that prints nothing and writes no file needs a digest of its result printed at the end. That also stops the compiler from removing work nobody uses.

Repeat this step after any rebuild. A match belongs to the two files that were compared, so record the SHA-256 of both executables too.

## 4. Time them

Use `bbench`, the comparison tool in the Blood source tree at `apps/bbench`. Get the source at the tag that matches your `blood --version`, and build it from the root of that tree. The source is large, about 250 MB unpacked, and the build takes about a minute:

```sh
git clone --depth 1 --branch v0.0.25 https://github.com/anomalyco/blood
(cd blood && blood build bbench.main --release -o ../bbench)
```

Then, still in your project's folder, put the original first, so it is the baseline:

```sh
./bbench -w 3 -r 20 --order abba \
  --tier strict-1to1 --cpu-target x86-64-v3 --caveat "overflow: wraps, both sides" \
  --bin ./old/mytool --bin ./new/mytool \
  --json result.json --markdown result.md \
  -n original './old/mytool input.dat' \
  -n blood './new/mytool input.dat'
```

- `--order abba` alternates the two, so heat and background load fall on both.
- `-w 3` discards three warm-up runs a side. `-r 20` times twenty. Never go below 10, and keep the count even.
- `--cpu-target` and `--caveat` are labels only. They change nothing in the build, so write the state you built. This example is a pair that wraps, as with a Go or gcc original; the Rust pair in step 2 is checked.
- `--bin` names the executable to size, once a side. For an interpreted original leave out both, ignore the tool's size column, and size both sides by hand: without `--bin` the tool sizes the first word of the command, which is the runtime.
- `bbench` compares standard output and exit codes again, and exits 1 when they differ. It does not compare files the programs write; step 3 does. Never pass `--no-verify` or `--ignore-failure`.
- The ratio is original time divided by Blood time. Above 1 means Blood took less time.
- `--tier strict-1to1` is for the same algorithm with checks in the same state. Use `idiomatic-safe` when each side is written its own usual way, and `unchecked` when safety checks are off. Never mix tiers in one table.

Before you start: close other work, plug in a laptop, and turn off low-power mode. On Linux and macOS add `--lock --max-load 0.5`. On Linux, for a single-threaded program, add `--pin` with one CPU number from the list `taskset -cp $$` prints. `--pin` works on Linux only and would starve a program that uses several threads. If `--max-load` stops the run, wait two minutes at most, then raise the limit and report the limit used.

`bbench` labels a result `exploratory`, not `publishable`, when `--pin` or `--lock` is missing, the load limit is missing or above 0.5, or there are fewer than 10 runs. The label describes the setup, not the verdict; print it in the report.

A run under about 5 ms mostly measures process start. Use a bigger input, or repeat the work inside the program the same number of times on both sides. Say in the report that times include process start.

If you cannot build `bbench`, the compiler has a paired comparison. It needs an even `--runs` of 6 or more; use 20:

```sh
blood profile --bin ./new/mytool --warmup 3 --runs 20 --against './old/mytool input.dat' -- input.dat
```

Do not hand `blood profile` the source entry for this. It would build its own version, not the file you ship. Report its verdict and reason as printed, `MIXED` included.

`blood bench` times `bench_*` functions inside Blood. Use it to see whether Blood code got slower between two versions. It never runs the original, so its number is not a comparison.

## 5. Decide what the numbers say

Copy the tool's verdict and its reason, for each input separately:

| What you see | What you report |
|---|---|
| Outputs differ, or a run failed | No result. |
| The tool says `inconclusive` or `NOISE` | "No measurable difference", with the median, the spread and the reason the tool gave. |
| The tool says faster | "Blood took less time on this input", with the ratio and its interval. |
| The tool says slower | "Blood was slower on this input", with the ratio and its interval. |
| The tool says `MIXED` | "`MIXED`", with the ratio, its interval and the reason the tool gave. |

- If the tool prints `NOISY`, measure once more on a quieter machine and report both sessions. Do not repeat until you like the answer. If it is still noisy, use the table and print the warning beside the result.
- Run the whole measurement a second time, in a new session. If the two sessions reach different verdicts, report "no measurable difference".
- Never present the fastest run as typical. Minimum and maximum may stand beside the median, never in place of it.
- Report every input measured, including those where Blood is slower or equal. Do not average them into one ratio.

## 6. Measure size

Read [references/measure-size.md](references/measure-size.md) for the commands on each system. For each side, record:

1. The release executable or library in bytes, after both were stripped with the same tool and the same option, on copies.
2. The file a person downloads, packed the same way on both sides.
3. Everything else it needs that is neither in that download nor already in the operating system: a language runtime, packages, shared libraries, data files. Give each one's download size, or write "none" and say how you checked.
4. The total of 2 and 3 for a machine that has nothing installed.

Blood already strips Linux release executables, so an original that was not stripped looks larger than it is. Size the build you timed. A build made small with `--opt z` and a build made fast are two different products.

## 7. Write the report

Fill in [references/report-template.md](references/report-template.md). Every field needs a value or "not measured" with the reason. Then:

- Follow your own report from a clean checkout in a new directory, using only what is written in it. If you had to know something else, add it.
- Remove host names, user names and full paths. `result.json` can hold full paths, so check it before you share it.
- State the limits: these programs, these inputs, this machine. One machine is one result. It is not "Blood is faster than Rust".
- Keep numbers copied from elsewhere out of the table of numbers you measured.

## Check before you hand it over

- [ ] For each input: the shared output's SHA-256, the exit codes, and the words "byte-identical", or "identical after sorting" with the reason.
- [ ] The two build commands side by side, with one CPU name and one overflow state, or a named difference for a toolchain that cannot match.
- [ ] Run count, warm-up count, order, median, spread and interval for both sides.
- [ ] "No measurable difference", "slower" and "larger" written wherever they are true.
- [ ] Stripped size, download size and extra needs for both sides.
- [ ] For a function in an app: both the alone and the in-app result.
- [ ] Any step you could not run on this system, named as not run.

## What differs by system

| | Linux | macOS | Windows |
|---|---|---|---|
| Blood support | Supported | Built programs need macOS 15.0 or newer by default; `MACOSX_DEPLOYMENT_TARGET` accepts 14.4 and later | Experimental in 0.0.25: x86-64 programs run; arm64 can only be built from another machine |
| `--pin`, `--hw` | Available; `--hw` needs permission to read CPU counters | Not available | Not available |
| `--max-load` | Available | Available | Not available; leave it out and say so |
| Stripped size in `bbench` | Yes | Yes | Yes, for 64-bit programs |

This skill is adapted from an MIT-licensed work. The credit is in [NOTICE](NOTICE) and the license is in [LICENSE](LICENSE).
