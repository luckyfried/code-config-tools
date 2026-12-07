#!/usr/bin/env bash
# Unattended Colab job helpers. Every subcommand is scoped to one --config state
# file, so parallel agents never see or stop each other's VMs.
set -euo pipefail

die() { echo "colab_job: $*" >&2; exit 1; }
[ $# -ge 2 ] || die "usage: colab_job.sh <preflight|grab|fuse|spawn|tail|wait|tunnel|teardown> <config> [args]"
cmd=$1 config=$2; shift 2
case "$config" in /*) ;; *) die "config must be an absolute path" ;; esac
C=(colab --config "$config")

own_sessions() {
  [ -s "$config" ] || return 0
  python3 -I -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1]))))' "$config"
}

# Ends this config's stop timer and its sleep. The parent goes first: a timer whose
# sleep ends while its parent lives goes on to stop the VMs at once.
end_fuse() {
  local f="$config.fuse.pid" pid kids
  [ -f "$f" ] || return 0
  pid=$(cat "$f")
  # Only a process started for this config: the pid may have been reused since.
  if ps -ww -p "$pid" -o args= 2>/dev/null | grep -qF -- "$config"; then
    kids=$(pgrep -P "$pid" || true)
    kill "$pid" 2>/dev/null || true
    [ -z "$kids" ] || kill $kids 2>/dev/null || true
    echo "FUSE_DISARMED pid=$pid"
  fi
  rm -f "$f"
}

# Hides the runtime's access token and drops the frame lines of an error panel.
clean() { sed -E -e 's/(proxy-token=)[^& ]+/\1<hidden>/g' -e '/^[[:space:]]*(╭|│|╰)/d'; }

# run_until <epoch-seconds> <cmd>...: runs cmd and ends it half a second before then (exit 124).
run_until() {
  python3 -I -c 'import subprocess, sys, time
try: sys.exit(subprocess.run(sys.argv[2:], timeout=max(0.1, int(sys.argv[1]) - time.time() - 0.5)).returncode)
except subprocess.TimeoutExpired: sys.exit(124)' "$@"
}

# Python sent ahead of spawn, tail and wait: the pid <log>.pid names, and whether it runs.
JOB_PY=$(cat <<'PY'
import os
def _job_pid(log):
    try:
        return int(open(log + ".pid").read())
    except (OSError, ValueError):
        return None
def _job_alive(pid):
    try:
        # The job is this kernel's child: reap it if finished, or it lingers as a zombie.
        if os.waitpid(pid, os.WNOHANG)[0]:
            return False
    except ChildProcessError:
        pass
    try:
        return open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False
PY
)

case "$cmd" in
preflight)
  # whoami never opens a browser; a failure means the cached sign-in is gone and
  # only a human can restore it, so stop instead of letting a later command prompt.
  "${C[@]}" whoami </dev/null >/dev/null 2>&1 || { echo "AUTH_MISSING: a human must run 'colab usage' once to sign in" >&2; exit 3; }
  "${C[@]}" usage </dev/null
  "${C[@]}" sessions </dev/null
  ;;

grab)
  # grab <name> <gpu>...: try each GPU in order until one is assigned.
  # Suffix +hm requests the high-RAM shape (A100+hm is the 80 GB A100).
  [ $# -ge 2 ] || die "usage: grab <config> <name> <gpu>..."
  name=$1; shift
  deadline=$(( $(date +%s) + ${GRAB_MAX_MINUTES:-30} * 60 ))
  while :; do
    for gpu in "$@"; do
      # Without RETRIES=0 each failed attempt blocks about 3 minutes.
      flags=(--gpu "${gpu%+hm}"); [ "$gpu" = "${gpu%+hm}" ] || flags+=(--high-mem)
      if COLAB_CLI_ASSIGN_RETRIES=0 "${C[@]}" new -s "$name" "${flags[@]}" </dev/null; then
        echo "GRABBED $gpu"; exit 0
      fi
    done
    [ "$(date +%s)" -lt "$deadline" ] || { echo "GRAB_TIMEOUT: none of $* assigned" >&2; exit 4; }
    sleep 30
  done
  ;;

fuse)
  # fuse <minutes>: an agent-independent watchdog that stops this config's VMs at
  # the deadline even if the agent session dies. Arming again replaces the timer.
  minutes=${1:?usage: fuse <config> <minutes>}
  case $minutes in ''|*[!0-9]*|0*) die "fuse minutes must be a whole number from 1 to 180" ;; esac
  [ "$minutes" -le 180 ] || die "fuse refuses $minutes minutes: the most is 180; arm 180 and arm again before it runs out"
  end_fuse
  nohup bash -c '
    sleep $(( $2 * 60 ))
    for n in $(python3 -I -c "import json,sys; print(\"\n\".join(json.load(open(sys.argv[1]))))" "$1" 2>/dev/null); do
      colab --config "$1" stop -s "$n" </dev/null
    done
    echo "FUSE_FIRED $(date -u +%FT%TZ)"
  ' fuse "$config" "$minutes" >"$config.fuse.log" 2>&1 &
  echo $! >"$config.fuse.pid"
  echo "FUSE_ARMED pid=$! minutes=$minutes"
  ;;

spawn)
  # spawn <name> <remote-script> <remote-log> [KEY=VALUE...]: start a remote .sh (bash)
  # or .py (python3) script detached from the kernel, so `colab exec` returns at once and nothing dies
  # on disconnect. KEY=VALUE pairs reach the script's environment via the kernel.
  # Safe to repeat: while the job <log>.pid names still runs, it prints ALREADY_RUNNING and starts nothing.
  [ $# -ge 3 ] || die "usage: spawn <config> <name> <remote-script> <remote-log> [KEY=VALUE...]"
  name=$1 script=$2 log=$3; shift 3
  envs=(--env "JOB_SCRIPT=$script" --env "JOB_LOG=$log") keys=""
  for kv in "$@"; do envs+=(--env "$kv"); keys+="${kv%%=*},"; done
  envs+=(--env "JOB_KEYS=$keys")
  { printf '%s\n' "$JOB_PY"; cat <<'PY'
import subprocess
# --env writes into the persistent kernel; hand the values to this child only and
# drop them from the kernel, so a later spawn that omits a key cannot inherit a stale value.
job = {k: os.environ.pop(k) for k in ("JOB_SCRIPT", "JOB_LOG", "JOB_KEYS")}
env = dict(os.environ, PYTHONUNBUFFERED="1")
for k in filter(None, job["JOB_KEYS"].split(",")):
    os.environ.pop(k, None)
script, log = job["JOB_SCRIPT"], job["JOB_LOG"]
pid = _job_pid(log)
if pid and _job_alive(pid):
    print("ALREADY_RUNNING", pid)
else:
    # The child writes the SPAWN line itself, so it lands before any of the script's output.
    with open(log, "ab") as out:
        p = subprocess.Popen(["bash", "-c", 'echo "=== SPAWN $$ $(date -u +%FT%TZ) ==="; exec "$@"', "spawn",
                              "python3" if script.endswith(".py") else "bash", script], env=env,
                             stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             start_new_session=True)
    open(log + ".pid", "w").write(str(p.pid))
    print("SPAWNED", p.pid)
PY
  } | run_until $(( $(date +%s) + 120 )) "${C[@]}" exec -s "$name" "${envs[@]}" || {
    rc=$?
    [ $rc -ne 124 ] || echo "colab_job: the runtime did not answer in 120 s. Run the same spawn again: it starts nothing twice." >&2
    exit $rc
  }
  ;;

tail)
  # tail <name> <remote-log> [lines]: print the log tail and whether the job still runs.
  [ $# -ge 2 ] || die "usage: tail <config> <name> <remote-log> [lines]"
  { printf '%s\n' "$JOB_PY"; cat <<'PY'
import pathlib
log, lines = pathlib.Path(os.environ.pop("JOB_LOG")), int(os.environ.pop("LINES"))
print("\n".join(log.read_text(errors="replace").splitlines()[-lines:]) if log.exists() else "NO_LOG")
pid = _job_pid(str(log))
print("JOB_RUNNING" if pid and _job_alive(pid) else "JOB_EXITED")
PY
  } | run_until $(( $(date +%s) + 90 )) "${C[@]}" exec -s "$1" --env "JOB_LOG=$2" --env "LINES=${3:-30}" || {
    rc=$?
    [ $rc -ne 124 ] || echo "colab_job: the runtime did not answer in 90 s. Run the same tail again." >&2
    exit $rc
  }
  ;;

wait)
  # wait <name> <remote-log> <regex> <max-seconds>: poll, one exec at a time, until a line
  # after the last SPAWN line matches (exit 0), the job has exited without one (exit 3), or
  # max-seconds pass (exit 4). It returns within max-seconds.
  [ $# -eq 4 ] || die "usage: wait <config> <name> <remote-log> <regex> <max-seconds>"
  name=$1 log=$2 regex=$3 max=$4
  case $max in ''|*[!0-9]*) die "max-seconds must be a whole number" ;; esac
  python3 -I -c 'import re, sys; re.compile(sys.argv[1])' "$regex" 2>/dev/null || die "not a Python regular expression: $regex"
  start=$(date +%s); end=$(( start + max )); last="(no poll answered)"; pause=3
  while :; do
    out=$({ printf '%s\n' "$JOB_PY"; cat <<'PY'
import re
log, rx = os.environ.pop("JOB_LOG"), re.compile(os.environ.pop("WAIT_RE"))
pid = _job_pid(log)
# Read whether it runs before reading the log, so a line written just before it exits is seen.
running = bool(pid) and _job_alive(pid)
try:
    lines = open(log, errors="replace").read().splitlines()
except FileNotFoundError:
    lines = []
starts = [i for i, l in enumerate(lines) if l.startswith("=== SPAWN ")]
lines = lines[starts[-1] + 1:] if starts else lines
hits = [l for l in lines if rx.search(l)]
print("WAIT_STATUS", "MATCH" if hits else "RUNNING" if running else "EXITED")
for l in (hits or lines)[-20:]:
    print("WAIT_LINE", l)
PY
    } | run_until "$end" "${C[@]}" exec -s "$name" --env "JOB_LOG=$log" --env "WAIT_RE=$regex" 2>&1) || true
    status=$(printf '%s\n' "$out" | sed -n 's/^WAIT_STATUS //p' | head -n 1)
    body=$(printf '%s\n' "$out" | sed -n 's/^WAIT_LINE //p')
    case $status in
      MATCH)   echo "WAIT_MATCH after $(( $(date +%s) - start )) s"; printf '%s\n' "$body"; exit 0 ;;
      EXITED)  echo "WAIT_EXITED: the job ended with no line matching the regex"; printf '%s\n' "$body"; exit 3 ;;
      RUNNING) last=$body ;;
      *)       msg=$(printf '%s\n' "$out" | clean | grep . | tail -n 1 || true)
               echo "colab_job: a wait poll failed: ${msg:-no answer in time}" >&2 ;;
    esac
    # Pause 3 s, then 6, 12, and 20 from then on, keeping the last 5 s for one more poll.
    left=$(( end - $(date +%s) ))
    [ "$left" -gt 5 ] || break
    sleep $(( left - 5 < pause ? left - 5 : pause ))
    pause=$(( pause * 2 < 20 ? pause * 2 : 20 ))
  done
  echo "WAIT_TIMEOUT after $(( $(date +%s) - start )) s: no line matched and no poll saw the job end"
  printf '%s\n' "$last"
  exit 4
  ;;

tunnel)
  # tunnel <name> <local-port> <remote-port>: forward a VM port to 127.0.0.1 here.
  [ $# -eq 3 ] || die "usage: tunnel <config> <name> <local-port> <remote-port>"
  ssh -N -L "127.0.0.1:$2:127.0.0.1:$3" \
    -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 \
    -o ProxyCommand="colab --config $config ssh --proxy-mode -s $1" \
    root@colab >"$config.tunnel.$2.log" 2>&1 </dev/null &
  pid=$!
  echo $pid >"$config.tunnel.$2.pid"
  for _ in $(seq 1 30); do
    if nc -z 127.0.0.1 "$2" 2>/dev/null; then echo "TUNNEL_UP 127.0.0.1:$2 pid=$pid"; exit 0; fi
    kill -0 $pid 2>/dev/null || { cat "$config.tunnel.$2.log" >&2; die "tunnel exited early"; }
    sleep 1
  done
  die "tunnel not listening after 30 s (see $config.tunnel.$2.log)"
  ;;

teardown)
  for n in $(own_sessions); do "${C[@]}" stop -s "$n" </dev/null || echo "STOP_FAILED $n" >&2; done
  for f in "$config".tunnel.*.pid; do
    [ -f "$f" ] && { kill "$(cat "$f")" 2>/dev/null || true; rm -f "$f"; }
  done
  "${C[@]}" sessions </dev/null
  # Keep the fuse armed until the task config confirms that no sessions remain.
  remaining=$(own_sessions) || { echo "TEARDOWN_INCOMPLETE: unable to read sessions" >&2; exit 5; }
  if [ -n "$remaining" ]; then
    printf 'TEARDOWN_INCOMPLETE: %s\n' "${remaining//$'\n'/ }" >&2
    exit 5
  fi
  end_fuse
  echo "TEARDOWN_OK $(date -u +%FT%TZ) — recheck 'colab usage' in about 10 minutes; billing lags"
  ;;

*) die "unknown subcommand: $cmd" ;;
esac
