# Timing sheet

Copy this into the project's working folder and fill it in. Every number is measured, not guessed.

## Header

- Film, and the version of its source:
- Bloodshot commit, and the version of the Blood compiler this checkout uses:
- Machine, system, graphics card:
- Graphics card used for 3D (the `compute:` and `trace:` lines, copied exactly; or "no card", from the setup report):
- Delivery flags, the same for every row:
- Requested width, height, rate, length, total frames, sound:
- Longest wait the person accepts:

## Shots

Save as `sheet.csv`. The rows below only show the form:

```csv
shot,start,end,one_s,range_s,range_frames,dedup
opening,0,240,9.0,33.0,25,0
glass close,240,420,12.0,60.0,9,0
end card,420,900,8.6,14.6,61,0
```

| Column | Meaning |
|---|---|
| `shot` | A name the person will recognise. No commas. |
| `start`, `end` | Frames in the film at the delivery rate, end exclusive. The first starts at 0, each next one starts where the last ended, the final one ends at the film's frame count. |
| `one_s` | Wall seconds of the whole one-frame command. |
| `range_s` | Wall seconds of the whole range command. |
| `range_frames` | `--to` minus `--from` of the range. At least 2. |
| `dedup` | The first number after `dedup` on the range's `rendered:` line. |

For those rows the time per frame is 1.0, 6.0 and 0.1 seconds. Startup is the largest of 8.0, 6.0 and
8.5. The projection is 8.5 + 240 × 1.0 + 180 × 6.0 + 480 × 0.1 = 1376.5 seconds, about 23 minutes. The
glass shot is a fifth of the frames and 78% of the time. An average over all 95 sampled frames would
have hidden that.

If a range spans less than 5 seconds more than its one-frame run, ordinary variation can swamp the
result. Lengthen it. If two runs of the same range differ by more than a tenth, something else is
using the machine or it is slowing as it heats up: note both and use the slower.

## Changes tried

| Shot | The one thing changed | Seconds per frame before | After | Stills compared | Visible difference | Kept |
|---|---|---|---|---|---|---|

## Result

| | Projected | Actual |
|---|---|---|
| Startup and drawing | | |
| Slowest shot | | |
| Finish time | | |

Reason for any difference over a fifth:
