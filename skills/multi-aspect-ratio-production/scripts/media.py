"""FFmpeg and ffprobe bindings shared by the reframing scripts.

Binaries are found through the FFMPEG and FFPROBE environment variables, then PATH.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}


def tool(name: str) -> str:
    found = os.environ.get(name.upper()) or shutil.which(name)
    if not found:
        raise RuntimeError(f"{name} not found: put it on PATH or set {name.upper()}")
    return found


def run(args: list[str], cwd: Path | None = None) -> str:
    done = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)
    if done.returncode:
        raise RuntimeError(f"{Path(args[0]).stem} failed: {done.stderr.strip()[-1500:]}")
    return done.stdout


def _fraction(text: str | None, default: str = "0") -> Fraction:
    if not text or text in ("N/A", "0/0", "0:1"):
        return Fraction(default)
    return Fraction(text.replace(":", "/"))


def probe(path: str | Path, count_frames: bool = False) -> dict:
    """Facts that matter for reframing, with rotation already applied to width and height."""
    args = [tool("ffprobe"), "-v", "error", "-of", "json", "-show_streams", "-show_format"]
    if count_frames:
        args.append("-count_frames")
    data = json.loads(run([*args, str(path)]))
    video = next((s for s in data["streams"]
                  if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise RuntimeError(f"{path}: no video stream")
    rotation = 0
    for side in video.get("side_data_list", []):
        if "rotation" in side:
            rotation = int(side["rotation"]) % 360
    width, height = video["width"], video["height"]
    sar = _fraction(video.get("sample_aspect_ratio"), "1") or Fraction(1)
    if rotation in (90, 270):
        width, height, sar = height, width, 1 / sar
    rate, average = _fraction(video.get("r_frame_rate")), _fraction(video.get("avg_frame_rate"))
    variable = bool(rate and average and abs(float(rate / average) - 1) > 0.001)
    # Start of the picture after FFmpeg has moved the earliest stream to zero.
    begin = float(data.get("format", {}).get("start_time") or 0)
    offset = max(0.0, float(video.get("start_time") or begin) - begin)
    duration = video.get("duration") or data.get("format", {}).get("duration")
    frames = video.get("nb_read_frames") or video.get("nb_frames")
    return {
        "width": width, "height": height, "sar": sar, "rotation": rotation,
        # The average is off by a hair when the last frame's duration is odd; prefer the nominal rate.
        "fps": (average if variable else rate) or average,
        "variable_rate": variable,
        "video_offset": round(offset, 6),
        "interlaced": video.get("field_order") in ("tt", "bb", "tb", "bt"),
        "duration": float(duration) if duration else None,
        "frames": int(frames) if frames else None,
        "pix_fmt": video.get("pix_fmt"),
        "codec": video.get("codec_name"),
        "color_range": video.get("color_range"),
        "color_space": video.get("color_space"),
        "color_transfer": video.get("color_transfer"),
        "color_primaries": video.get("color_primaries"),
        "audio_streams": sum(s["codec_type"] == "audio" for s in data["streams"]),
    }


def setparams(info: dict) -> str:
    """Filter that labels raw frames with the source colour tags without converting them.

    Label frames with this, not with output options such as -colorspace: on frames of
    unknown colour, those make FFmpeg 9 convert the matrix and shift every colour.
    """
    pairs = (("color_primaries", "color_primaries"), ("color_trc", "color_transfer"),
             ("colorspace", "color_space"), ("range", "color_range"))
    values = [f"{name}={info[key]}" for name, key in pairs if info.get(key) not in (None, "unknown")]
    return "setparams=" + ":".join(values) + "," if values else ""


def full_range(info: dict) -> bool:
    return info.get("color_range") == "pc" or str(info.get("pix_fmt", "")).startswith("yuvj")


def to_limited(info: dict) -> str:
    """Filter suffix that brings full-range (phone, screen) video to the limited range players expect."""
    return ",scale=out_range=tv,format=yuv420p" if full_range(info) else ""


def x264_args(crf: int = 18, preset: str = "medium") -> list[str]:
    return ["-c:v", "libx264", "-crf", str(crf), "-preset", preset, "-pix_fmt", "yuv420p",
            "-movflags", "+faststart"]
