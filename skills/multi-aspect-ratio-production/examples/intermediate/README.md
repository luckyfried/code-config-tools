# Intermediate: follow a moving subject and export four ratios

A two-shot clip with a subject that walks, stops and walks back. The crop path holds, moves and
eases like an operated camera, resets at the cut, and four verified files come out of one command.

Status: Tested with Python 3.13, NumPy 2.5.5, SciPy 1.18.1, opencv-python-headless 5.1.0.95,
FFmpeg 9.1 on Windows 11.

Run from the repository root:

```bash
python examples/make_source.py --out out/intermediate
python scripts/track_crop.py out/intermediate/clip.mp4 --method colour --hsv 170 150 80 8 255 255 --ratios 9:16 1:1 4:5 --renderer none --out-dir out/intermediate/tracked
cp examples/intermediate/job.json out/intermediate/job.json
python scripts/export_ratios.py out/intermediate/job.json --out-dir out/intermediate/delivery
```

On PowerShell use `Copy-Item` for the third line. The job file is copied because its paths are read
relative to its own folder.

Expected result, as observed here:

| Ratio | Crop | Enlargement | Peak speed (px per frame) | Frames outside margins |
|---|---|---|---|---|
| 9:16 | 608 x 1080 | 1.78 | 32.9 | 0 |
| 1:1 | 1080 x 1080 | 1.00 | 33.3 | 0 |
| 4:5 | 864 x 1080 | 1.25 | 33.4 | 0 |

The 9:16 peak is 1.3 crop widths per second, over the 1.0 review level in
`references/advanced-techniques.md`: the pack crosses 1140 px in 2.5 seconds. On a real job this is
the shot to re-time, widen with padding, or cut.

`delivery/manifest.json` lists four outputs with an empty `problems` list each. Open
`tracked/clip_9x16_check.jpg` before trusting the numbers.

## Try the other subject sources

The same clip with other methods, measured against the true boxes:

| Command change | Result observed here |
|---|---|
| `--method template --init 260 430 260 420` | No margin violations |
| `--method mil --init 260 430 260 420` | Report says 0 violations, but the tracker drifted: 40 frames break the margin against the true box |
| `--method motion` | Stops with "subject lost in 22% of a shot": a subject that stands still joins the background |
| `--smoother gaussian` | No violations, but the frame is moving in 99.5% of frames (77 to 81% with the L1 solver) |
| `--smoother none` | No violations, peak acceleration 4.0 px per frame squared (1.1 with L1) for 9:16 |

The MIL row is why the check sheet exists. The report can only test the box it was given.
