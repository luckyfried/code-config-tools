#!/usr/bin/env python3
"""Generate the test footage used by the examples: a two-shot clip with a moving subject.

The subject is a red pack (flat colour, so colour tracking works) that walks across a
textured studio floor; shot two starts at frame 96 on a different backdrop.
Writes clip.mp4 (1920x1080, 24 fps, 8 s, with a tone) and truth.json (true boxes).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

W, H, FPS, FRAMES, CUT = 1920, 1080, 24, 192, 96
PACK_W, PACK_H = 260, 420


def box_at(n: int) -> list[int]:
    """True subject box: ease across shot one with a pause, then drift back in shot two."""
    if n < CUT:
        t = min(max((n - 16) / 60, 0), 1)
        eased = t * t * (3 - 2 * t)
        x = 260 + 1140 * eased
        y = 430 + 14 * math.sin(n / 5)
    else:
        t = (n - CUT) / (FRAMES - CUT - 1)
        x = 1250 - 760 * t + 24 * math.sin(n / 7)
        y = 400
    return [int(round(x)), int(round(y)), PACK_W, PACK_H]


def draw(n: int):
    import numpy as np
    from PIL import Image, ImageDraw

    second = n >= CUT
    top, bottom = ((24, 34, 52), (60, 82, 110)) if not second else ((214, 206, 190), (150, 138, 120))
    ramp = np.linspace(0, 1, H)[:, None, None]
    frame = (np.array(top) * (1 - ramp) + np.array(bottom) * ramp).astype("uint8")
    image = Image.fromarray(np.repeat(frame, W, axis=1), "RGB")
    pen = ImageDraw.Draw(image)
    line = (90, 110, 138) if not second else (132, 120, 104)
    for k in range(-12, 13):
        pen.line([(W / 2 + k * 60, 700), (W / 2 + k * 320, H)], fill=line, width=3)
    for k in range(6):
        y = 700 + (k * k) * 15
        pen.line([(0, y), (W, y)], fill=line, width=2)
    x, y, w, h = box_at(n)
    pen.ellipse([x - 30, y + h - 22, x + w + 30, y + h + 26], fill=(20, 22, 30) if not second else (110, 100, 88))
    pen.rounded_rectangle([x, y, x + w - 1, y + h - 1], radius=26, fill=(214, 32, 40))
    pen.rectangle([x + 28, y + 90, x + w - 29, y + 200], fill=(246, 240, 228))
    pen.ellipse([x + 96, y + 250, x + 164, y + 318], fill=(250, 190, 60))
    return image


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=Path("out"))
    args = parser.parse_args()
    ffmpeg = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not ffmpeg:
        print("error: ffmpeg not found: put it on PATH or set FFMPEG", file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    clip = args.out / "clip.mp4"
    process = subprocess.Popen(
        [ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000",
         "-shortest", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
         "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
         "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "96k", str(clip)],
        stdin=subprocess.PIPE)
    for n in range(FRAMES):
        process.stdin.write(draw(n).tobytes())
    process.stdin.close()
    if process.wait():
        print("error: ffmpeg failed", file=sys.stderr)
        return 1
    (args.out / "truth.json").write_text(
        json.dumps({"boxes": [box_at(n) for n in range(FRAMES)], "cuts": [CUT]}), encoding="utf-8")
    print(f"wrote {clip} and {args.out / 'truth.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
