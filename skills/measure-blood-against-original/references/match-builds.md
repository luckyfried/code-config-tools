# Build both sides for the same CPU, with the same checks

Check each compiler's version and its own help before you copy a flag. Write the final commands in the report exactly as run.

## Pick the CPU once

Use one row for both sides.

| Machine | Blood | rustc / cargo | clang | gcc | go |
|---|---|---|---|---|---|
| x86-64 with AVX2 | `BLOOD_CPU=x86-64-v3` (the default) | `-C target-cpu=x86-64-v3` | `-march=x86-64-v3` | `-march=x86-64-v3` | `GOAMD64=v3` |
| x86-64 without AVX2 | `BLOOD_CPU=x86-64` | `-C target-cpu=x86-64` | `-march=x86-64` | `-march=x86-64` | `GOAMD64=v1` |
| Apple silicon Mac | `BLOOD_CPU=apple-m1` (the default) | `-C target-cpu=apple-m1` | `-mcpu=apple-m1` | see below | no CPU names, see below |
| Linux arm64, example for a Neoverse N1 or newer | `BLOOD_CPU=neoverse-n1` | `-C target-cpu=neoverse-n1` | `-mcpu=neoverse-n1` | `-mcpu=neoverse-n1` | nearest: `GOARM64=v8.2,lse` |

- The Blood default on Linux arm64 is `armv8.2-a` with dot product and LSE atomics, and on Windows arm64 `armv8-a` with LSE and crypto. For clang and gcc on Linux arm64 you can match the default itself with `-march=armv8.2-a+dotprod+lse`.
- For another arm64 processor, use a name all the compilers know. `rustc --print target-cpus` and `clang -mcpu=help` list theirs.
- Do not use `native` for a result others will rerun. It means a different CPU on each machine, and two compilers may read the same machine differently. If you must, use it on both sides and record the processor model.
- `BLOOD_CPU` is ignored when Blood builds for another kind of processor, apart from `generic`. Build on the kind of machine you measure on.
- On a Mac, `gcc` is usually Apple's clang. Read `gcc --version` and use the matching column.
- Go cannot name an Apple or Neoverse core. Set the nearest `GOARM64` level the machine supports (Go 1.23 or newer) and report the remaining difference.
- Some Blood hashing and encryption code checks the CPU while running and uses faster instructions when present. Go does this in places too. Matching flags does not remove that. Mention it when the work is hashing or encryption.

**Check it.** On x86-64, add `--check-isa` to the `bbench` command. It disassembles both files and counts the instructions in them that use the 256-bit and 512-bit registers. A 512-bit count above zero on one side of a `x86-64-v3` pair needs an explanation; system libraries that choose their code while running can be the cause. The count shows what is in the file, not what ran or what was allowed, so the build commands remain the proof.

## Pick the overflow state once

| | Checked: overflow stops the program | Wrapping: overflow carries on |
|---|---|---|
| Blood | the default, in release builds too | `@overflow(wrap)` on every function in the measured path |
| Rust | `overflow-checks=true` | the release default; `overflow-checks=false` to be explicit |
| Go | not available | always |
| clang | the sanitizer flags below | `-fwrapv` |
| gcc | signed integers only | `-fwrapv` |

- **Default choice: checked for Rust and clang, wrapping for Go and gcc.** If the shipped Blood code is checked, a wrapping pair needs a second Blood build, from a copy of the source with `@overflow(wrap)` added. Never edit the shipped source for this. Report that build as the matched pair, and the shipped checked build as an "as shipped" pair.
- `@overflow(wrap)` covers the function it is written on. Helpers it calls, and standard library code, keep their own state. Mark the helpers in the hot path too, and say that library code was left as it is.
- `@overflow(wrap)` also masks shift counts. Division by zero and the smallest signed value divided by -1 still stop the program.
- Do not switch a shipped function to wrapping only to win a benchmark. An overflow that used to stop the program would then return a wrong number.
- Code that wraps on purpose, such as a hash, must wrap on both sides: `wrapping_add` and its relatives in Blood and in Rust.
- Blood, Rust and Go check array bounds. C does not. No flag here makes them equal, so write "bounds checks: Blood yes, C no" in the report.

## Commands

Environment variables are written the macOS and Linux way. In PowerShell set them first, on their own line: `$env:BLOOD_CPU = "x86-64-v3"`. Remove them afterwards.

### Blood

```sh
BLOOD_CPU=x86-64-v3 blood build mytool.main --release --db ./fresh-db -o ./new/mytool
```

A release build uses optimization level 3 and no link-time optimization, except that a shared library (`--cdylib`) for Linux or macOS gets thin link-time optimization by default. `--opt` and `--lto` change that. If you turn link-time optimization on for one side, turn it on for the other, or report it as a separate pair.

### Rust

```sh
RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release --config profile.release.overflow-checks=true
rustc -C opt-level=3 -C target-cpu=x86-64-v3 -C overflow-checks=yes -o ./old/mytool main.rs
```

- Cargo's release defaults are level 3, overflow checks off, link-time optimization `false`, 16 code generation units, and no symbol stripping. Read `[profile.release]` in the original's `Cargo.toml` and record what it changes.
- `RUSTFLAGS` replaces `rustflags` set in a cargo config file; the two are not joined. If the project has its own flags there, repeat them.

### Go

```sh
GOAMD64=v3 go build -trimpath -ldflags="-s -w" -o ./old/mytool .
```

- The default is `GOAMD64=v1`. Go has no optimization level to choose. `go env GOAMD64 GOARM64 CGO_ENABLED` shows the values in use, and `go version -m ./old/mytool` shows the settings stored in the file.
- Go has a garbage collector. Leave its settings as shipped and name any you changed.

### C with clang

```sh
clang -O3 -march=x86-64-v3 -ffp-contract=off \
  -fsanitize=signed-integer-overflow,unsigned-integer-overflow,shift \
  -fsanitize-trap=all -o ./old/mytool main.c
```

- This is the checked build. `-fsanitize-trap=all` makes a failed check stop the program without linking an extra library.
- C widens 8-bit and 16-bit values to `int` before arithmetic, so these flags miss a value that is cut off when it is stored back. Blood's checks stop there. If the code uses such types, name that difference in the report.
- Unsigned overflow is legal in C, so code that relies on it will stop here. Then use the wrapping pair: drop the `-fsanitize` flags, add `-fwrapv`, and use `@overflow(wrap)` in Blood.

### C with gcc

```sh
gcc -O3 -march=x86-64-v3 -ffp-contract=off -fwrapv -o ./old/mytool main.c
```

gcc has a check for signed overflow and none for unsigned, so it cannot match Blood's checked state when the code uses unsigned numbers. Use the wrapping pair.

If the original ships at `-O2`, measure `-O2` as the "as shipped" pair and `-O3` as the matched pair.

## Floating point

Blood never joins a multiply and an add into one instruction by itself. clang does by default, gcc does unless it is in a strict `-std=` mode, and Go may on some processors. The last digits can then differ, and the outputs will not be byte-identical. Pass `-ffp-contract=off` to the C compilers. In Go, write the product as an explicit conversion, `float64(x*y) + z`. Never use `-ffast-math` on one side only.

## Other things to match

- Threads: the same number on both sides. `BLOOD_THREADS` sets Blood's worker count for its task pool.
- Memory allocator: name the one each side uses. A Rust or C program that ships with a special one keeps it, and the report says so.
- Input and output: the same buffering. Unbuffered printing on one side can be the whole difference.
