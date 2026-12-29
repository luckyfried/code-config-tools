# Basic: one still, four crops, guides on the vertical

Shows the reframing arithmetic on a single frame and what a 9:16 crop from a 1080p master costs.

Status: Tested with Python 3.13, Pillow 13.0.0, FFmpeg 9.1 on Windows 11.

Run from the repository root (FFmpeg on PATH):

```bash
python examples/make_source.py --out out/basic
ffmpeg -y -ss 3.5 -i out/basic/clip.mp4 -frames:v 1 out/basic/frame.png
python scripts/reframe.py plan --source 1920x1080 --subject 1400 418 260 420 --margins 0.08 0.08 0.08 0.08
ffmpeg -y -i out/basic/frame.png -vf "crop=608:1080:1226:0:exact=1,scale=1080:1920:flags=lanczos,setsar=1" -frames:v 1 out/basic/vertical.png
python scripts/safe_areas.py draw --size 1080x1920 --profile vertical-social-house --on out/basic/vertical.png --out out/basic/vertical_guides.png
```

`make_source.py` writes an 8 second, 1920x1080, 24 fps clip with a red pack and its true box per
frame. At 3.5 seconds the pack is at (1400, 418), 260 x 420.

Expected result from `plan` (exit code 0):

| Ratio | Window (x, y, w, h) | Enlargement |
|---|---|---|
| 16:9 | 0, 0, 1920, 1080 | 1.00 |
| 9:16 | 1226, 0, 608, 1080 | 1.78 |
| 1:1 | 840, 0, 1080, 1080 | 1.00 |
| 4:5 | 1056, 0, 864, 1080 | 1.25 |

The 9:16 row is the point: a 1080p master is enlarged 1.78 times to fill 1080x1920, so fine detail
goes soft. From a 3840x2160 master the same delivery is a reduction.

In `vertical_guides.png` the pack sits inside the amber rectangle, where this house profile allows
graphics; the shaded surround is where interface overlays are expected.
