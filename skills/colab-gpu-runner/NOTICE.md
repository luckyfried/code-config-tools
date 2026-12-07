# Notice

This skill is a modified copy of `assets/skills/colab-gpu-runner` from https://github.com/aimpact-inc/repo-harness (main branch, copied 2026-12-05).

License: MIT. The full text, with the original copyright line, is in `LICENSE`.

## Changes

- `spawn` is safe to repeat: while the job its log's pid file names still runs, it prints `ALREADY_RUNNING <pid>` and starts nothing.
- `spawn` writes `=== SPAWN <pid> <UTC time> ===` to the log before the script's output, and runs the script with `PYTHONUNBUFFERED=1` so log lines appear as they are written.
- New subcommand `wait <config> <name> <log> <regex> <max-seconds>`: polls one `colab exec` at a time until a line after the last SPAWN line matches (exit 0), the job ends without one (exit 3), or the time is up (exit 4).
- `tail` and `wait` reap a finished job, so a job that has ended is not reported as running.
- `fuse` ends an existing timer and its `sleep` before arming a new one, and refuses more than 180 minutes.
- `teardown` ends the timer's `sleep` as well as the timer.
- SKILL.md: the three rules that hold on every run (stop the runtime, never print the token, one `colab exec` at a time) come first, with one filter line for the token and the error-panel frames.
- SKILL.md: the standard flow reads the usage rate right after the runtime starts, and the report gives this runtime's rate times its hours beside the balance difference.
- SKILL.md: one job that fills the card runs at a time; markers are matched only after the last SPAWN line; `spawn` can fail the way `tail` can and is run again.
