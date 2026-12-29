#!/usr/bin/env python3
"""Perspective-camera framing maths for per-ratio renders (no Blender needed).

Coordinates are in "tangent space" of the camera: u = x / depth (right positive),
v = y / depth (up positive). A frame is a rectangle there: (cu, cv, width, height).
Changing only focal length and lens shift moves and resizes that rectangle without
moving the camera, so perspective is identical in every ratio.

As a command this prints the horizontal and vertical field of view of each ratio:

  camera_fit.py --lens 50 --sensor 36 --from 1920x1080 --to 1080x1920 1080x1080
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Frame:
    cu: float
    cv: float
    width: float
    height: float


def frame_of(lens: float, sensor_width: float, sensor_height: float, sensor_fit: str,
             shift_x: float, shift_y: float, size: tuple[int, int]) -> Frame:
    """Frame of a Blender camera. AUTO fits sensor_width to the longer image side;
    shifts are fractions of the fitted side."""
    w, h = size
    if sensor_fit == "AUTO":
        horizontal, sensor = w >= h, sensor_width
    else:
        horizontal = sensor_fit == "HORIZONTAL"
        sensor = sensor_width if horizontal else sensor_height
    fitted = sensor / lens
    width = fitted if horizontal else fitted * w / h
    return Frame(shift_x * fitted, shift_y * fitted, width, width * h / w)


def camera_for(frame: Frame, sensor_width: float) -> dict:
    """Lens and shift that produce `frame` with sensor_fit HORIZONTAL."""
    return {"sensor_fit": "HORIZONTAL", "sensor_width": sensor_width, "lens": sensor_width / frame.width,
            "shift_x": frame.cu / frame.width, "shift_y": frame.cv / frame.width}


def keep_width(original: Frame, size: tuple[int, int]) -> Frame:
    return Frame(original.cu, original.cv, original.width, original.width * size[1] / size[0])


def keep_height(original: Frame, size: tuple[int, int]) -> Frame:
    return Frame(original.cu, original.cv, original.height * size[0] / size[1], original.height)


def fit_subject(points: list[tuple[float, float]], size: tuple[int, int], margins) -> Frame:
    """Smallest frame of the ratio `size` with every projected point inside the margins
    (left, top, right, bottom as fractions), centred in the safe region."""
    if not points:
        raise ValueError("no subject points in front of the camera")
    left, top, right, bottom = margins
    if left + right >= 1 or top + bottom >= 1:
        raise ValueError("opposite margins must sum to less than 1")
    us, vs = [p[0] for p in points], [p[1] for p in points]
    aspect = size[0] / size[1]
    width = max((max(us) - min(us)) / (1 - left - right), (max(vs) - min(vs)) * aspect / (1 - top - bottom))
    if width <= 0:
        raise ValueError("subject has no size")
    height = width / aspect
    cu = (max(us) + min(us)) / 2 - (left - right) / 2 * width
    cv = (max(vs) + min(vs)) / 2 - (bottom - top) / 2 * height
    return Frame(cu, cv, width, height)


def margins_of(points: list[tuple[float, float]], frame: Frame) -> list[float]:
    """Actual [left, top, right, bottom] clearance of the points, as fractions of the frame."""
    us, vs = [p[0] for p in points], [p[1] for p in points]
    u0, v0 = frame.cu - frame.width / 2, frame.cv - frame.height / 2
    return [(min(us) - u0) / frame.width, (v0 + frame.height - max(vs)) / frame.height,
            (u0 + frame.width - max(us)) / frame.width, (min(vs) - v0) / frame.height]


def matching_fstop(fstop: float, lens: float, new_lens: float, original: Frame, new: Frame,
                   mode: str) -> float:
    """f-number for the re-fitted lens.

    keep-aperture: same physical aperture diameter (lens / N), as if only the crop changed.
    keep-look: blur disc keeps the same size relative to the short side of the frame.
    """
    diameter = lens / fstop
    if mode == "keep-look":
        diameter *= min(new.width, new.height) / min(original.width, original.height)
    elif mode != "keep-aperture":
        raise ValueError("dof must be keep-aperture or keep-look")
    return new_lens / diameter


def fov_degrees(frame: Frame) -> tuple[float, float]:
    """Field of view of an unshifted frame of this size."""
    return (math.degrees(2 * math.atan(frame.width / 2)), math.degrees(2 * math.atan(frame.height / 2)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lens", type=float, default=50.0)
    parser.add_argument("--sensor", type=float, default=36.0)
    parser.add_argument("--from", dest="source", default="1920x1080")
    parser.add_argument("--to", nargs="+", default=["1080x1920", "1080x1080", "1080x1350"])
    args = parser.parse_args(argv)

    def size(text: str) -> tuple[int, int]:
        w, h = (int(v) for v in text.lower().split("x"))
        return w, h

    original = frame_of(args.lens, args.sensor, 24.0, "AUTO", 0, 0, size(args.source))
    rows = []
    for text in args.to:
        for label, frame in (("auto (unchanged camera)",
                              frame_of(args.lens, args.sensor, 24.0, "AUTO", 0, 0, size(text))),
                             ("keep-height", keep_height(original, size(text))),
                             ("keep-width", keep_width(original, size(text)))):
            h_fov, v_fov = fov_degrees(frame)
            rows.append({"size": text, "strategy": label, "horizontal_fov": round(h_fov, 2),
                         "vertical_fov": round(v_fov, 2),
                         "lens_horizontal_fit": round(args.sensor / frame.width, 2)})
    h_fov, v_fov = fov_degrees(original)
    print(json.dumps({"source": {"size": args.source, "horizontal_fov": round(h_fov, 2),
                                 "vertical_fov": round(v_fov, 2)}, "targets": rows}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
