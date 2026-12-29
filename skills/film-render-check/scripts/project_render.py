#!/usr/bin/env python3
"""Project a film's render time from a per-shot timing sheet (CSV).

Reads one CSV file, prints a table, writes nothing. Python 3 standard library only.

Columns: shot,start,end,one_s,range_s,range_frames,dedup
  start,end      the shot's frames in the film, end exclusive
  one_s          wall seconds of a one-frame render inside the shot
  range_s        wall seconds of the sample range, same settings
  range_frames   frames in the sample range (2 or more)
  dedup          repeated frames in the sample, from the "rendered:" line

While the full render runs, add --at-frame and --elapsed to compare it to the sheet.
"""
import argparse
import csv
import math
import sys

COLUMNS = ["shot", "start", "end", "one_s", "range_s", "range_frames", "dedup"]


def stop(message):
    sys.exit("project_render: " + message)


def clock(seconds):
    s = int(round(seconds))
    return "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            stop("missing column(s): " + ", ".join(missing))
        shots = []
        for line in reader:
            name = line["shot"]
            try:
                shot = {c: int(line[c]) for c in ("start", "end", "range_frames", "dedup")}
                shot.update({c: float(line[c]) for c in ("one_s", "range_s")})
            except (TypeError, ValueError):
                stop("shot %s: a value is missing or not a number" % name)
            shot["name"] = name
            shots.append(shot)
    if not shots:
        stop("the sheet has no shots")
    return sorted(shots, key=lambda s: s["start"])


def measure(shots, total_frames):
    expected = 0
    for s in shots:
        name = s["name"]
        if s["start"] != expected:
            stop("shot %s starts at %d, expected %d: shots must cover the film once, "
                 "with no gap or overlap" % (name, s["start"], expected))
        if s["end"] <= s["start"]:
            stop("shot %s: end must be greater than start" % name)
        if not 2 <= s["range_frames"] <= s["end"] - s["start"]:
            stop("shot %s: range_frames must be 2 up to the shot's length" % name)
        if not 0 <= s["dedup"] < s["range_frames"]:
            stop("shot %s: dedup must be 0 up to range_frames - 1" % name)
        if not (math.isfinite(s["one_s"]) and math.isfinite(s["range_s"])
                and 0 < s["one_s"] < s["range_s"]):
            stop("shot %s: the range must take longer than one frame; "
                 "use a longer range" % name)
        extra = s["range_s"] - s["one_s"]
        s["per"] = extra / (s["range_frames"] - 1)
        s["startup"] = max(0.0, s["one_s"] - s["per"])
        s["frames"] = s["end"] - s["start"]
        s["total"] = s["frames"] * s["per"]
        s["notes"] = []
        if extra < 5:
            s["notes"].append("under 5 s of signal, use a longer range")
        if s["dedup"]:
            s["notes"].append("%d repeated frames in sample, may read low" % s["dedup"])
        expected = s["end"]
    if expected != total_frames:
        stop("the shots end at frame %d but the film has %d frames" % (expected, total_frames))


def seconds_before(shots, frame):
    return sum(max(0, min(frame, s["end"]) - s["start"]) * s["per"] for s in shots)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sheet")
    parser.add_argument("--frames", type=int, required=True, help="total frames in the film")
    parser.add_argument("--runs", type=int, default=1,
                        help="commands the film is split into, one after another")
    parser.add_argument("--at-frame", type=int, help="frames finished so far, from the film's start")
    parser.add_argument("--elapsed", type=float, help="wall seconds since this command started")
    parser.add_argument("--from-frame", type=int, default=0,
                        help="first frame this command had to render (a chunk), "
                             "or the frame of the last check when --from-elapsed is given")
    parser.add_argument("--from-elapsed", type=float,
                        help="wall seconds at --from-frame, to measure only since the last check")
    args = parser.parse_args()
    if args.runs < 1:
        stop("--runs must be 1 or more")
    if (args.at_frame is None) != (args.elapsed is None):
        stop("--at-frame and --elapsed go together")
    if args.from_elapsed is not None and args.at_frame is None:
        stop("--from-elapsed needs --at-frame and --elapsed")
    for value in (args.elapsed, args.from_elapsed):
        if value is not None and not (math.isfinite(value) and value >= 0):
            stop("--elapsed and --from-elapsed must be finite and 0 or more")

    shots = load(args.sheet)
    measure(shots, args.frames)
    startup = max(s["startup"] for s in shots)
    drawing = sum(s["total"] for s in shots)
    total = startup * args.runs + drawing

    print("%-20s %8s %10s %10s %6s" % ("shot", "frames", "s/frame", "time", "share"))
    for s in shots:
        note = "  (" + "; ".join(s["notes"]) + ")" if s["notes"] else ""
        print("%-20s %8d %10.3f %10s %5.0f%%%s" % (
            s["name"][:20], s["frames"], s["per"], clock(s["total"]),
            100 * s["total"] / total, note))
    print("%-20s %8d %10s %10s %5.0f%%" % (
        "startup", args.runs, "", clock(startup * args.runs), 100 * startup * args.runs / total))
    print("projected total: %s (%.0f s)" % (clock(total), total))

    if args.at_frame is None:
        return
    if not 0 <= args.from_frame < args.at_frame <= args.frames:
        stop("need from-frame < at-frame <= frames")
    planned = seconds_before(shots, args.at_frame) - seconds_before(shots, args.from_frame)
    actual = args.elapsed - (startup if args.from_elapsed is None else args.from_elapsed)
    if actual <= 0 and args.from_elapsed is not None:
        stop("--elapsed must be greater than --from-elapsed")
    if actual <= 0:
        print("running: still inside the projected startup time, check again later")
        return
    ratio = actual / planned
    left = drawing - seconds_before(shots, args.at_frame)
    current = next(s["name"] for s in shots if args.at_frame <= s["end"])
    print("running: frame %d, shot %s, %.2fx the projected time per frame" % (
        args.at_frame, current, ratio))
    print("drawing left to the film's end: %s if the rest keeps to the sheet, "
          "%s at the present ratio" % (clock(left), clock(left * ratio)))


if __name__ == "__main__":
    main()
