#!/usr/bin/env python3
"""Build the images in assets/previews from the outputs of the examples.

  make_previews.py ratios   --plates DIR  --out assets/previews/four-ratios-safe-areas.jpg
  make_previews.py layout   --stills DIR  --out assets/previews/responsive-layout.jpg
  make_previews.py tracking --work DIR    --out assets/previews/tracked-reframe.gif

ratios reads <name>_0001.png from blender_ratio_render.py and draws safe_areas.py
guides on each; layout tiles the Remotion stills; tracking animates the source with
the solved 9:16 window beside the exported result. Needs Pillow; tracking needs ffmpeg.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import safe_areas  # noqa: E402

NAMES = ("16x9", "9x16", "1x1", "4x5")
PROFILES = {"16x9": "ebu-r95", "9x16": "vertical-social-house", "1x1": "social-feed-house",
            "4x5": "social-feed-house"}


def tile(images: list, labels: list[str], height: int = 300, gap: int = 8):
    scaled = [i.resize((round(i.width * height / i.height), height), Image.LANCZOS) for i in images]
    sheet = Image.new("RGB", (sum(i.width for i in scaled) + gap * (len(scaled) - 1), height + 22), "white")
    pen, x = ImageDraw.Draw(sheet), 0
    for image, label in zip(scaled, labels):
        sheet.paste(image, (x, 0))
        pen.text((x + 4, height + 6), label, fill=(30, 30, 30))
        x += image.width + gap
    if sheet.width > 960:
        sheet = sheet.resize((960, round(sheet.height * 960 / sheet.width)), Image.LANCZOS)
    return sheet


def ratios(folder: Path):
    images = []
    for name in NAMES:
        base = Image.open(folder / f"{name}_0001.png").convert("RGBA")
        areas = safe_areas.rects(*base.size, safe_areas.load_profile(PROFILES[name]))
        images.append(Image.alpha_composite(base, safe_areas.overlay(*base.size, areas)).convert("RGB"))
    return tile(images, [f"{n.replace('x', ':')}  {PROFILES[n]}" for n in NAMES], height=340)


def layout(folder: Path):
    images = [Image.open(folder / f"card-{n}.png").convert("RGB") for n in NAMES]
    return tile(images, [n.replace("x", ":") for n in NAMES], height=340)


def frames_of(path: Path, width: int, height: int, step: int) -> list:
    ffmpeg = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    raw = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-vf",
                          f"select=not(mod(n\\,{step})),scale={width}:{height}", "-fps_mode", "vfr",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    size = width * height * 3
    return [Image.frombytes("RGB", (width, height), raw[i:i + size]) for i in range(0, len(raw), size)]


def tracking(work: Path, step: int = 6) -> list:
    plan = json.loads((work / "tracked" / "clip_9x16.path.json").read_text(encoding="utf-8"))
    width, height = 432, 243
    scale = width / 1920
    source = frames_of(work / "clip.mp4", width, height, step)
    output = frames_of(work / "tracked" / "clip_9x16.mp4", 136, 243, step)
    frames = []
    for index, (left, right) in enumerate(zip(source, output)):
        x = plan["x"][index * step] * scale
        crop_w = plan["crop"][0] * scale
        shade = Image.new("RGBA", left.size, (0, 0, 0, 0))
        pen = ImageDraw.Draw(shade)
        pen.rectangle([0, 0, x, height], fill=(0, 0, 0, 120))
        pen.rectangle([x + crop_w, 0, width, height], fill=(0, 0, 0, 120))
        pen.rectangle([x, 0, x + crop_w - 1, height - 1], outline=(255, 190, 0, 255), width=2)
        sheet = Image.new("RGB", (width + 8 + 136, height), "white")
        sheet.paste(Image.alpha_composite(left.convert("RGBA"), shade).convert("RGB"), (0, 0))
        sheet.paste(right, (width + 8, 0))
        frames.append(sheet)
    return frames


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kind", choices=("ratios", "layout", "tracking"))
    parser.add_argument("--plates", "--stills", "--work", dest="folder", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.kind == "tracking":
        frames = tracking(args.folder)
        # One shared palette keeps the file small and stops flicker between frames.
        palette = frames[0].quantize(colors=128)
        frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
        frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=250, loop=0, optimize=True)
    else:
        image = ratios(args.folder) if args.kind == "ratios" else layout(args.folder)
        image.save(args.out, quality=88)
    print(f"wrote {args.out} ({args.out.stat().st_size // 1024} kB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
