# Report template

Copy everything below the line. Replace each `<...>`. If something was not done, write "not measured" and why. Repeat the tables for each input.

---

# <program or function>: Blood against <original, language>

**Result.** <One sentence for each input: less time, slower, `MIXED`, or no measurable difference, with ratio and interval.> <One sentence on size: smaller, larger or about the same.> This holds for these programs and inputs on this machine only.

**Kind of comparison:** <compiled against compiled / compiled against interpreted>
**Algorithm:** <the same on both sides / changed: what changed. The gain is reported as an algorithm change>

## Machine

| | |
|---|---|
| Processor | <model, number of cores> |
| Memory | <size> |
| System | <name, version, processor type; real or virtual machine> |
| Power and load | <plugged in, power mode, load limit used, pinned core or none> |
| Date | <UTC date> |

## The two sides

| | Original | Blood |
|---|---|---|
| Source | <version or commit, public address if there is one> | <version or commit> |
| Compiler or runtime | <full version line> | <output of `blood --version`> |
| Exact build command | `<command, with environment variables>` | `<command, with environment variables>` |
| CPU target | <name> | <the same name, or the difference and its reason> |
| Integer overflow | <checked / wraps> | <the same> |
| Array bounds checks | <yes / no> | yes |
| Optimization, link-time optimization | <level, on or off> | <level, on or off> |
| Threads, allocator | <number, name> | <number, name> |
| SHA-256 of the timed file | <hash> | <hash> |

## Inputs and same-work check

| Input | How to get it | Bytes | SHA-256 | Exit codes | Shared output SHA-256 |
|---|---|---|---|---|---|
| <name> | <address, or generator command with its seed> | <n> | <hash> | <a / b> | <hash> |

Standard output and every written file matched on all inputs above, checked before timing: <yes / identical after sorting lines, and why the order is unspecified / the inputs that differed, which have no result>.

## Speed

Command: `<exact command>`
Runs: <n> timed a side, <n> warm-up runs discarded, order <A B B A>. Times <include / do not include> process start.

| Input | Side | Median | Spread (middle half) | Min to max | Peak memory |
|---|---|---|---|---|---|
| <name> | Original | | | | |
| <name> | Blood | | | | |

Ratio, original time divided by Blood time: <ratio>, 95% interval <low> to <high>.
Verdict: <less time / slower / `MIXED` / no measurable difference, with the tool's reason>. Label and warnings from the tool: <`publishable` or `exploratory`; any `NOISY` line>.
Second session: <ratio, interval, verdict>.

### As shipped (only if the shipped settings differ from the matched ones)

<The same tables, with what differs.>

### In the app (only for a function an app calls)

App and version: <...>. How it calls Blood: <library, separate process, WebAssembly>. Batch size: <n>. App restarts: <n>.

| Measurement | Original median | Blood median | Ratio and interval | Verdict |
|---|---|---|---|---|
| Alone | | | | |
| In the app, conversion included | | | | |
| Empty call | does not apply | | | |
| Whole action: small, typical, large | | | | |

### Interpreted original (only if it applies)

Runtime: <version, source, processor type>. Cold: <medians, start-up included>. Do-nothing program: <medians>. Warm: <medians, after how many discarded calls>.

## Size

Strip command used on both: `<command>`. Packing command used on both: `<command>`.

| | Original | Blood |
|---|---|---|
| Stripped file, bytes | | |
| Download, bytes | | |
| Also needed, with sizes | <list or "none", and how it was checked> | <list or "none", and how it was checked> |
| Total, nothing installed | | |
| Total, runtime already installed | | |

## Differences that remain

<Everything not equal between the sides: bounds checks, CPU naming, garbage collector, start-up, library code.>

## Rerun it

```sh
<every command in order, from an empty directory to the numbers above>
```

Not done on this machine: <steps and systems>.
