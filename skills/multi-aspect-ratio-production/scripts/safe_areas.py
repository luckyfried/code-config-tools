#!/usr/bin/env python3
"""Safe-area rectangles, guide overlays and layout checks for any frame size.

  safe_areas.py rects --size 1920x1080 --profile ebu-r95
  safe_areas.py draw  --size 1080x1920 --profile vertical-social-house --out guide.png
  safe_areas.py draw  --size 1080x1920 --on frame.png --out frame_guides.png
  safe_areas.py check --size 1080x1920 --profile vertical-social-house --layout layout.json

layout.json: {"elements": [{"name": "headline", "box": [x, y, w, h], "area": "graphics"}]}
draw writes PNG (needs Pillow) or SVG (standard library), chosen by the file suffix.
Exit codes: 0 success, 1 bad input, 2 an element is outside its safe area.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

PROFILES = Path(__file__).resolve().parent.parent / "templates" / "safe-areas.json"
COLOURS = {"action": (0, 200, 255), "graphics": (255, 190, 0)}


def load_profile(name: str, path: Path = PROFILES) -> dict:
    profiles = json.loads(path.read_text(encoding="utf-8"))["profiles"]
    if name not in profiles:
        raise ValueError(f"unknown profile {name!r}; choose from {', '.join(sorted(profiles))}")
    return profiles[name]


def rect(width: int, height: int, margins: list[float]) -> list[int]:
    """[x, y, w, h] of the safe rectangle; each margin is rounded to whole pixels."""
    left, top, right, bottom = margins
    x, y = math.floor(width * left + 0.5), math.floor(height * top + 0.5)
    return [x, y, width - x - math.floor(width * right + 0.5), height - y - math.floor(height * bottom + 0.5)]


def rects(width: int, height: int, profile: dict) -> dict:
    return {area: rect(width, height, profile[area]) for area in ("action", "graphics")}


def check_layout(width: int, height: int, profile: dict, elements: list[dict]) -> list[dict]:
    areas = rects(width, height, profile)
    problems = []
    for element in elements:
        area = element.get("area", "graphics")
        if area not in areas:
            raise ValueError(f"element {element.get('name')!r}: area must be action or graphics")
        sx, sy, sw, sh = areas[area]
        x, y, w, h = element["box"]
        over = {"left": sx - x, "top": sy - y, "right": (x + w) - (sx + sw), "bottom": (y + h) - (sy + sh)}
        over = {edge: round(v, 2) for edge, v in over.items() if v > 0}
        if over:
            problems.append({"name": element.get("name"), "area": area, "outside_by": over})
    return problems


def svg(width: int, height: int, areas: dict) -> str:
    stroke = max(2, round(min(width, height) / 400))
    body = "".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="rgb{COLOURS[name]}" '
        f'stroke-width="{stroke}"/><text x="{x + 8}" y="{y + 6 * stroke + 8}" fill="rgb{COLOURS[name]}" '
        f'font-family="monospace" font-size="{8 * stroke}">{name}</text>'
        for name, (x, y, w, h) in areas.items())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">{body}</svg>\n')


def overlay(width: int, height: int, areas: dict, shade: bool = True):
    """Transparent RGBA guide layer; the region outside 'graphics' is lightly shaded."""
    from PIL import Image, ImageDraw

    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pen = ImageDraw.Draw(layer)
    stroke = max(2, round(min(width, height) / 400))
    if shade:
        x, y, w, h = areas["graphics"]
        pen.rectangle([0, 0, width, height], fill=(255, 40, 40, 45))
        pen.rectangle([x, y, x + w - 1, y + h - 1], fill=(0, 0, 0, 0))
    for name, (x, y, w, h) in areas.items():
        pen.rectangle([x, y, x + w - 1, y + h - 1], outline=(*COLOURS[name], 255), width=stroke)
    return layer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("rects", "draw", "check"))
    parser.add_argument("--size", required=True, help="e.g. 1080x1920")
    parser.add_argument("--profile", default="ebu-r95")
    parser.add_argument("--profiles-file", type=Path, default=PROFILES)
    parser.add_argument("--out", type=Path, help="draw: .png or .svg")
    parser.add_argument("--on", type=Path, help="draw: composite the PNG guides over this image")
    parser.add_argument("--no-shade", action="store_true")
    parser.add_argument("--layout", type=Path, help="check: element boxes in output pixels")
    args = parser.parse_args(argv)
    try:
        width, height = (int(v) for v in args.size.lower().split("x"))
        profile = load_profile(args.profile, args.profiles_file)
        areas = rects(width, height, profile)
        if args.command == "rects":
            print(json.dumps({"size": [width, height], "profile": args.profile, **areas}, indent=2))
        elif args.command == "check":
            if not args.layout:
                parser.error("check needs --layout")
            elements = json.loads(args.layout.read_text(encoding="utf-8"))["elements"]
            problems = check_layout(width, height, profile, elements)
            print(json.dumps({"checked": len(elements), "problems": problems}, indent=2))
            return 2 if problems else 0
        else:
            if not args.out:
                parser.error("draw needs --out")
            args.out.parent.mkdir(parents=True, exist_ok=True)
            if args.out.suffix.lower() == ".svg":
                args.out.write_text(svg(width, height, areas), encoding="utf-8")
            else:
                from PIL import Image

                layer = overlay(width, height, areas, not args.no_shade)
                if args.on:
                    base = Image.open(args.on).convert("RGBA")
                    if base.size != (width, height):
                        raise ValueError(f"{args.on} is {base.size[0]}x{base.size[1]}, not {width}x{height}")
                    layer = Image.alpha_composite(base, layer).convert("RGB")
                layer.save(args.out)
            print(f"wrote {args.out}")
    except ImportError:
        print("error: Pillow is required for PNG output: python -m pip install pillow", file=sys.stderr)
        return 1
    except (ValueError, KeyError, OSError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
