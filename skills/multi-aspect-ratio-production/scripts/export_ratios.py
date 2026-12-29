#!/usr/bin/env python3
"""Batch-export every delivery ratio from one production and verify each file.

  export_ratios.py deliverables.json --out-dir out/delivery

The job file (see templates/deliverables.json) names a source and a list of outputs.
Modes: center, subject (protect a box), path (from track_crop.py), fit-pad, fit-blur,
master (a dedicated render of that ratio). Relative paths are read from the job file's
folder. An output may name its own "source" (one file per shot) and an "overlay" (an RGBA
PNG of the output size: titles, logo). Writes manifest.json with the verification result of every output.

Exit codes: 0 all outputs verified, 1 bad job or tool failure, 2 verification failed.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import media  # noqa: E402
import reframe  # noqa: E402
import track_crop  # noqa: E402

MODES = ("center", "subject", "path", "fit-pad", "fit-blur", "master")


def load_job(path: Path) -> dict:
    job = json.loads(path.read_text(encoding="utf-8"))
    outputs = job.get("outputs")
    if not outputs:
        raise ValueError("job has no outputs")
    seen = set()
    for item in outputs:
        name = item.get("name")
        if not name or name in seen or Path(name).name != name:
            raise ValueError(f"every output needs a unique plain file name, got {name!r}")
        seen.add(name)
        if item.get("mode") not in MODES:
            raise ValueError(f"{name}: mode must be one of {', '.join(MODES)}")
        width, height = item["size"]
        if width % 2 or height % 2:
            raise ValueError(f"{name}: {width}x{height} has an odd side")
        required = {"subject": "subject", "path": "path_file", "master": "master"}.get(item["mode"])
        if required and required not in item:
            raise ValueError(f"{name}: mode {item['mode']} needs '{required}'")
    if "source" not in job and any(o["mode"] != "master" and "source" not in o for o in outputs):
        raise ValueError("job needs a 'source'")
    return job


def video_graph(item: dict, info: dict) -> str:
    """Filtergraph from [0:v] to [framed] for every mode except path."""
    width, height = item["size"]
    sq_w, sq_h = reframe.square_size(info["width"], info["height"], info["sar"])
    square = f"scale={sq_w}:{sq_h}:flags=lanczos,setsar=1," if info["sar"] != 1 else ""
    mode = item["mode"]
    if mode in ("center", "subject"):
        subject = reframe.Box(*item["subject"]) if mode == "subject" else None
        margins = reframe.Margins(*item.get("margins", [0.05] * 4))
        placed = reframe.place_window(sq_w, sq_h, Fraction(width, height), subject, margins,
                                      item.get("on_infeasible", "fail"))
        if placed["violations"] and item.get("on_infeasible", "fail") == "fail":
            raise ValueError(f"{item['name']}: subject breaks the margins: {placed['violations']}")
        chain = reframe.filter_chain(sq_w, sq_h, placed["window"], width, height,
                                     pad_colour=item.get("pad_colour", "black"))
        return f"[0:v]{square}{chain}[framed]"
    fit = (f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2:"
           "flags=lanczos")
    if mode == "fit-pad":
        return (f"[0:v]{square}{fit},pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:"
                f"color={item.get('pad_colour', 'black')},setsar=1[framed]")
    if mode == "fit-blur":
        return (f"[0:v]{square}split[a][b];"
                f"[a]scale={width}:{height}:force_original_aspect_ratio=increase:flags=bilinear,"
                f"crop={width}:{height},gblur=sigma={item.get('blur', 30)}[bg];"
                f"[b]{fit}[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[framed]")
    # master: already composed for this ratio, so only conform it.
    error = abs((sq_w / sq_h) / (width / height) - 1)
    if error > 0.005:
        raise ValueError(f"{item['name']}: master is {sq_w}x{sq_h}, not the {width}x{height} ratio")
    return f"[0:v]{square}scale={width}:{height}:flags=lanczos,setsar=1[framed]"


def overlay_graph(graph: str, info: dict) -> str:
    """Composite input 1 (an RGBA still) over [framed], converting it with the source matrix."""
    space = info["color_space"]
    if space in (None, "unknown"):
        matrix = "bt709" if info["height"] >= 720 else "bt601"  # the usual player assumption
    else:
        matrix = "bt601" if space in ("smpte170m", "bt470bg") else "bt709"
    return (f"{graph};[1:v]scale=out_color_matrix={matrix}:out_range=tv,format=yuva420p[layer];"
            "[framed][layer]overlay=0:0:format=auto[v]")


def verify(path: Path, item: dict, info: dict) -> list[str]:
    """Differences between the written file and what was asked for."""
    got = media.probe(path, count_frames=True)
    expected = {
        "width": item["size"][0], "height": item["size"][1], "sar": Fraction(1),
        "fps": info["fps"], "pix_fmt": "yuv420p",
        "audio_streams": 1 if info["audio_streams"] else 0,
    }
    if media.full_range(info):
        expected["color_range"] = "tv"
    if info["frames"]:
        expected["frames"] = info["frames"]
    for key in ("color_space", "color_transfer", "color_primaries"):
        if info[key] not in (None, "unknown"):
            expected[key] = info[key]
    problems = [f"{key}: expected {want}, got {got[key]}" for key, want in expected.items() if got[key] != want]
    drift = got["video_offset"] - info["video_offset"]
    if info["audio_streams"] and abs(drift) > 0.5 / float(info["fps"] or 25):
        problems.append(f"picture moved {drift:+.3f} s against the sound")
    return problems


def export_one(item: dict, job: dict, base: Path, out: Path, dry_run: bool) -> dict:
    encode = {"crf": 18, "preset": "medium", **job.get("encode", {})}
    source = base / (item["master"] if item["mode"] == "master" else item.get("source") or job["source"])
    if not source.is_file():
        raise ValueError(f"{item['name']}: {source.name} does not exist")
    info = media.probe(source, count_frames=True)
    if info["color_transfer"] in media.HDR_TRANSFERS:
        raise ValueError(f"{source.name} is HDR; tone map it deliberately before an SDR export")
    if info["interlaced"]:
        raise ValueError(f"{source.name} is interlaced; deinterlace first: -vf bwdif=mode=send_frame")
    record = {"name": item["name"], "mode": item["mode"], "source": source.name, "file": out.name,
              "notes": []}
    if info["variable_rate"]:
        record["notes"].append("source frame rate is variable")

    if item["mode"] == "path":
        if info["sar"] != 1 or info["rotation"]:
            raise ValueError(f"{item['name']}: path mode needs square pixels and no rotation flag")
        plan = json.loads((base / item["path_file"]).read_text(encoding="utf-8"))
        if [plan["width"], plan["height"]] != item["size"]:
            raise ValueError(f"{item['name']}: path file was solved for {plan['width']}x{plan['height']}")
        if len(plan["x"]) != info["frames"]:
            raise ValueError(f"{item['name']}: path has {len(plan['x'])} frames, source {info['frames']}")
        if "overlay" in item:
            raise ValueError(f"{item['name']}: add overlays in a second pass with mode 'master'")
        record["upscale"] = round(item["size"][0] / plan["crop"][0], 3)
        if not dry_run:
            track_crop.render_subpixel(str(source), out, plan["x"], plan["y"], plan["crop"], item["size"],
                                       info, encode["crf"], encode["preset"])
    else:
        graph = video_graph(item, info)
        inputs = ["-i", str(source)]
        if "overlay" in item:
            layer = base / item["overlay"]
            if not layer.is_file():
                raise ValueError(f"{item['name']}: overlay {item['overlay']} does not exist")
            art = media.probe(layer)
            if [art["width"], art["height"]] != list(item["size"]):
                raise ValueError(f"{item['name']}: overlay is {art['width']}x{art['height']}, "
                                 f"not {item['size'][0]}x{item['size'][1]}")
            inputs += ["-i", str(layer)]
            graph = overlay_graph(graph, info)
        else:
            graph = graph.replace("[framed]", "[v]") if graph.endswith("[framed]") else graph
        limited = media.to_limited(info)
        if limited:
            graph = graph.replace("[0:v]", f"[0:v]{limited[1:]},", 1)
            record["notes"].append("full-range source converted to limited range")
        command = [media.tool("ffmpeg"), "-v", "error", "-y", *inputs, "-filter_complex", graph,
                   "-map", "[v]", "-map", "0:a:0?", *media.x264_args(encode["crf"], encode["preset"]),
                   "-c:a", "aac", "-b:a", "192k", str(out)]
        record["filtergraph"] = graph
        if not dry_run:
            media.run(command)

    if not dry_run:
        record["problems"] = verify(out, item, info)
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("job", type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--only", nargs="*", help="output names to export")
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    parser.add_argument("--dry-run", action="store_true", help="plan and print, encode nothing")
    args = parser.parse_args(argv)
    try:
        job = load_job(args.job)
        items = [o for o in job["outputs"] if not args.only or o["name"] in args.only]
        if not items:
            raise ValueError("--only matched no output")
        args.out_dir.mkdir(parents=True, exist_ok=True)
        clash = [i["name"] for i in items if (args.out_dir / f"{i['name']}.mp4").exists()]
        if clash and not (args.force or args.dry_run):
            raise ValueError(f"would overwrite {', '.join(clash)}; use --force")
        records = [export_one(i, job, args.job.resolve().parent, args.out_dir.resolve() / f"{i['name']}.mp4",
                              args.dry_run) for i in items]
        manifest = {"job": args.job.name, "dry_run": args.dry_run, "outputs": records}
        if not args.dry_run:
            (args.out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(json.dumps(manifest, indent=2))
    except (RuntimeError, ValueError, OSError, KeyError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    return 2 if any(r.get("problems") for r in records) else 0


if __name__ == "__main__":
    sys.exit(main())
