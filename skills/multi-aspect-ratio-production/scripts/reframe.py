#!/usr/bin/env python3
"""Reframing arithmetic: crop windows that keep a subject box inside safe margins.

All geometry is in square (display) pixels. A "window" is a rectangle of the target
aspect ratio laid over the source. Where it extends past the source it is padded.

Subcommands:
  plan     crop/pad/scale plan per target ratio, with the FFmpeg filter chain
  protect  region of a master that survives every centre crop
  canvas   smallest open-matte canvas that contains every deliverable at full size

Exit codes: 0 success, 1 bad input, 2 a subject cannot be kept inside the margins.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from fractions import Fraction

UPSCALE_WARNING = 1.25  # house threshold: above this, softness is visible on detail

DEFAULT_SIZES = {
    "16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350),
}


@dataclass(frozen=True)
class Box:
    """Left, top, width, height in square source pixels."""
    x: float
    y: float
    w: float
    h: float

    @property
    def x2(self) -> float:
        return self.x + self.w

    @property
    def y2(self) -> float:
        return self.y + self.h


@dataclass(frozen=True)
class Margins:
    """Fractions of the output frame that the subject must stay out of."""
    left: float = 0.05
    top: float = 0.05
    right: float = 0.05
    bottom: float = 0.05

    def __post_init__(self) -> None:
        values = (self.left, self.top, self.right, self.bottom)
        if min(values) < 0 or self.left + self.right >= 1 or self.top + self.bottom >= 1:
            raise ValueError("margins must be >= 0 and opposite margins must sum to less than 1")


def parse_ratio(text: str) -> Fraction:
    """'9:16', '1080x1920' or '2.39' as an exact width/height fraction."""
    for sep in (":", "x", "/"):
        if sep in text:
            left, right = text.split(sep, 1)
            value = Fraction(left.strip()) / Fraction(right.strip())
            break
    else:
        value = Fraction(text.strip())
    if value <= 0:
        raise ValueError(f"aspect ratio must be positive: {text!r}")
    return value


def even(value: float) -> int:
    """Nearest even integer, never below 2. 4:2:0 video needs even dimensions."""
    return max(2, 2 * math.floor(value / 2 + 0.5))


def square_size(width: int, height: int, sar: Fraction = Fraction(1)) -> tuple[int, int]:
    """Display size in square pixels of a stored raster with sample aspect ratio `sar`."""
    if sar <= 0:
        sar = Fraction(1)
    if sar == 1:  # nothing is resampled, so an odd side can only be cropped, never rounded up
        return 2 * (width // 2), 2 * (height // 2)
    return even(width * float(sar)), even(height)


def max_crop(src_w: int, src_h: int, ratio: Fraction) -> tuple[int, int]:
    """Largest even-dimension crop of `ratio` that fits inside the source."""
    if Fraction(src_w, src_h) > ratio:
        h = 2 * (src_h // 2)
        w = min(even(h * float(ratio)), 2 * (src_w // 2))
    else:
        w = 2 * (src_w // 2)
        h = min(even(w / float(ratio)), 2 * (src_h // 2))
    return w, h


def aspect_error(w: int, h: int, ratio: Fraction) -> float:
    """Relative stretch introduced by rounding the crop to even pixels."""
    return abs((w / h) / float(ratio) - 1)


def allowed_range(lo: float, hi: float, size: float, m_before: float, m_after: float) -> tuple[float, float]:
    """Window origins that keep [lo, hi] inside the margins of a window of `size`.

    An empty range (first > second) means the subject is larger than the safe span.
    """
    return hi - (1 - m_after) * size, lo - m_before * size


def centred_origin(lo: float, hi: float, size: float, m_before: float, m_after: float) -> float:
    """Origin that puts the subject in the middle of the safe span (not of the frame)."""
    safe_centre = (m_before + (1 - m_after)) / 2 * size
    return (lo + hi) / 2 - safe_centre


def _clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def place_window(src_w: int, src_h: int, ratio: Fraction, subject: Box | None,
                 margins: Margins, on_infeasible: str = "fail") -> dict:
    """Place a window of `ratio` over the source.

    on_infeasible: 'fail' and 'clamp' keep the window inside the source and report the
    violation; 'pad' lets the window leave the source (and grow) so the subject fits.
    """
    cw, ch = max_crop(src_w, src_h, ratio)
    if subject is None:
        x, y = 2 * round((src_w - cw) / 4), 2 * round((src_h - ch) / 4)
        return {"window": [x, y, cw, ch], "violations": [], "padded": False}

    if subject.w <= 0 or subject.h <= 0:
        raise ValueError("the subject box needs a positive width and height")
    if subject.x < -2 or subject.y < -2 or subject.x2 > src_w + 2 or subject.y2 > src_h + 2:
        raise ValueError(f"the subject box ends at ({subject.x2:g}, {subject.y2:g}), outside the {src_w}x{src_h} "
                         "source; give x y w h in square source pixels")

    ww, wh = cw, ch
    if on_infeasible == "pad":
        need_w = subject.w / (1 - margins.left - margins.right)
        need_h = subject.h / (1 - margins.top - margins.bottom)
        grow = max(1.0, need_w / cw, need_h / ch)
        if grow > 1:
            ww, wh = 2 * math.ceil(cw * grow / 2), 2 * math.ceil(ch * grow / 2)

    origin = []
    for lo, hi, size, source, before, after in (
        (subject.x, subject.x2, ww, src_w, margins.left, margins.right),
        (subject.y, subject.y2, wh, src_h, margins.top, margins.bottom),
    ):
        low, high = allowed_range(lo, hi, size, before, after)
        want = centred_origin(lo, hi, size, before, after)
        # Inside the source when the window fits; centred on the source axis otherwise.
        inside = (0, source - size) if size <= source else ((source - size) / 2,) * 2
        value = _clamp(want, inside[0], inside[1])
        if low <= high and not low <= value <= high:
            nearest = _clamp(value, low, high)
            if inside[0] <= nearest <= inside[1] or on_infeasible == "pad":
                value = nearest
            else:
                value = _clamp(nearest, inside[0], inside[1])
        origin.append(2 * math.floor(value / 2 + 0.5))

    x, y = origin
    return {
        "window": [x, y, ww, wh],
        "violations": violations(subject, (x, y, ww, wh), margins),
        "padded": x < 0 or y < 0 or x + ww > src_w or y + wh > src_h,
    }


def violations(subject: Box, window: tuple, margins: Margins, tolerance: float = 1.0) -> list[dict]:
    """Edges on which the subject intrudes into the margin, with the depth in source pixels."""
    x, y, w, h = window
    checks = {
        "left": x + margins.left * w - subject.x,
        "top": y + margins.top * h - subject.y,
        "right": subject.x2 - (x + (1 - margins.right) * w),
        "bottom": subject.y2 - (y + (1 - margins.bottom) * h),
    }
    return [{"edge": edge, "pixels": round(depth, 2)} for edge, depth in checks.items() if depth > tolerance]


def filter_chain(src_w: int, src_h: int, window: list[int], out_w: int, out_h: int,
                 sar: Fraction = Fraction(1), pad_colour: str = "black") -> str:
    """FFmpeg -vf chain: square the pixels, crop the covered part, pad the rest, scale."""
    x, y, w, h = window
    steps = []
    if sar not in (Fraction(1), Fraction(0)):
        steps.append(f"scale={src_w}:{src_h}:flags=lanczos")
    cx, cy = max(x, 0), max(y, 0)
    cw, ch = min(x + w, src_w) - cx, min(y + h, src_h) - cy
    steps.append(f"crop={cw}:{ch}:{cx}:{cy}:exact=1")
    if (cw, ch) != (w, h):
        steps.append(f"pad={w}:{h}:{cx - x}:{cy - y}:color={pad_colour}")
    steps.append(f"scale={out_w}:{out_h}:flags=lanczos")
    steps.append("setsar=1")
    return ",".join(steps)


def plan(src_w: int, src_h: int, targets: list[tuple[str, int, int]], subject: Box | None = None,
         margins: Margins = Margins(), sar: Fraction = Fraction(1),
         on_infeasible: str = "fail", pad_colour: str = "black") -> dict:
    """One plan per (name, out_w, out_h) target."""
    sq_w, sq_h = square_size(src_w, src_h, sar)
    outputs = []
    for name, out_w, out_h in targets:
        if out_w % 2 or out_h % 2:
            raise ValueError(f"{name}: output {out_w}x{out_h} has an odd side; 4:2:0 needs even sizes")
        ratio = Fraction(out_w, out_h)
        placed = place_window(sq_w, sq_h, ratio, subject, margins, on_infeasible)
        x, y, w, h = placed["window"]
        upscale = max(out_w / w, out_h / h)
        warnings = []
        if upscale > UPSCALE_WARNING:
            warnings.append(f"enlarged {upscale:.2f}x; render or source a larger master for this ratio")
        if placed["padded"]:
            warnings.append("window extends past the source; padding is visible")
        outputs.append({
            "name": name, "width": out_w, "height": out_h, **placed,
            "upscale": round(upscale, 4),
            "aspect_error": round(aspect_error(w, h, ratio), 6),
            "source_area_used": round(
                (min(x + w, sq_w) - max(x, 0)) * (min(y + h, sq_h) - max(y, 0)) / (sq_w * sq_h), 4),
            "filter": filter_chain(sq_w, sq_h, placed["window"], out_w, out_h, sar, pad_colour),
            "warnings": warnings,
        })
    return {"source": {"width": src_w, "height": src_h, "sar": str(sar), "square": [sq_w, sq_h]},
            "outputs": outputs}


def protected_region(src_w: int, src_h: int, ratios: list[Fraction], margins: Margins = Margins(0, 0, 0, 0)) -> Box:
    """Centred region of the master inside the margins of every centre crop."""
    lefts, tops, rights, bottoms = [], [], [], []
    for ratio in ratios:
        w, h = max_crop(src_w, src_h, ratio)
        x, y = (src_w - w) / 2, (src_h - h) / 2
        lefts.append(x + margins.left * w)
        rights.append(x + (1 - margins.right) * w)
        tops.append(y + margins.top * h)
        bottoms.append(y + (1 - margins.bottom) * h)
    return Box(max(lefts), max(tops), min(rights) - max(lefts), min(bottoms) - max(tops))


def open_matte_canvas(targets: list[tuple[str, int, int]]) -> tuple[int, int]:
    """Canvas from which every target is a pure centre crop with no scaling."""
    return max(t[1] for t in targets), max(t[2] for t in targets)


def parse_target(text: str) -> tuple[str, int, int]:
    """'9:16', '9:16=720x1280' or '1080x1920'."""
    name, _, size = text.partition("=")
    if not size:
        if name in DEFAULT_SIZES:
            return (name, *DEFAULT_SIZES[name])
        size = name
    if "x" not in size:
        raise ValueError(f"{text!r}: give a size, for example {name}=2048x1024")
    width, height = (int(v) for v in size.split("x"))
    return name, width, height


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("plan", "protect", "canvas"):
        p = sub.add_parser(command)
        p.add_argument("--ratios", nargs="+", default=list(DEFAULT_SIZES), help="e.g. 16:9 9:16 4:5=2160x2700")
        if command != "canvas":
            p.add_argument("--source", required=True, help="stored size, e.g. 3840x2160")
            p.add_argument("--margins", nargs=4, type=float, metavar=("L", "T", "R", "B"),
                           default=[0.05] * 4 if command == "plan" else [0.0] * 4,
                           help="fractions of the output frame")
        if command == "plan":
            p.add_argument("--subject", nargs=4, type=float, metavar=("X", "Y", "W", "H"),
                           help="box to protect, in square source pixels")
            p.add_argument("--sar", default="1:1", help="source sample aspect ratio, e.g. 4:3")
            p.add_argument("--on-infeasible", choices=("fail", "clamp", "pad"), default="fail")
            p.add_argument("--pad-colour", default="black")
    args = parser.parse_args(argv)
    try:
        targets = [parse_target(t) for t in args.ratios]
        code = 0
        if args.command == "canvas":
            w, h = open_matte_canvas(targets)
            result = {"canvas": [w, h], "pixels": w * h}
        else:
            src_w, src_h = (int(v) for v in args.source.lower().split("x"))
            margins = Margins(*args.margins)
            if args.command == "protect":
                ratios = [Fraction(w, h) for _, w, h in targets]
                box = protected_region(src_w, src_h, ratios, margins)
                result = {"protected": [round(v, 2) for v in (box.x, box.y, box.w, box.h)],
                          "fraction_of_width": round(box.w / src_w, 4),
                          "fraction_of_height": round(box.h / src_h, 4)}
            else:
                subject = Box(*args.subject) if args.subject else None
                sar = parse_ratio(args.sar)
                result = plan(src_w, src_h, targets, subject, margins, sar,
                              args.on_infeasible, args.pad_colour)
                if args.on_infeasible == "fail" and any(o["violations"] for o in result["outputs"]):
                    code = 2
    except (ValueError, ZeroDivisionError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    if code == 2:
        print("error: the subject breaks the margins in at least one ratio; use --on-infeasible "
              "pad, supply a dedicated master, or reduce the protected box", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
