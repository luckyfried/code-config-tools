#!/usr/bin/env python3
"""Subject-tracking crop path for reframing video, with cinematic smoothing.

Finds the subject in every frame (or reads boxes you supply), solves a crop path that
keeps it inside the safe margins while moving as little as possible, and renders it.

Examples:
  track_crop.py in.mp4 --method colour --hsv 0 120 80 10 255 255 --ratios 9:16 4:5 --out-dir out
  track_crop.py in.mp4 --method mil --init 420 300 180 260 --ratios 9:16 --out-dir out
  track_crop.py in.mp4 --boxes boxes.json --ratios 9:16 --renderer ffmpeg --out-dir out

Sources must be constant frame rate with square pixels. Needs numpy, scipy and
opencv-python-headless; FFmpeg for rendering.
Exit codes: 0 success, 1 bad input or tool failure, 2 subject breaks margins.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import media  # noqa: E402
import reframe  # noqa: E402

# Weights of the first, second and third differences of the path. Grundmann et al. (2011)
# recommend penalising jerk about an order of magnitude more than the other two.
WEIGHTS = (10.0, 1.0, 100.0)


def need(module: str, package: str | None = None):
    try:
        return __import__(module, fromlist=["_"])
    except ImportError as problem:
        raise RuntimeError(f"{package or module} is required: python -m pip install {package or module}") from problem


# ---------------------------------------------------------------- path solving (pure)

def axis_bounds(lo, hi, size: float, source: float, m_before: float, m_after: float):
    """Per-frame allowed window origins on one axis, and the preferred origin.

    lo and hi are the subject edges per frame. Frames that cannot satisfy both the
    margins and the source edges are pinned to the closest possible origin.
    """
    np = need("numpy")
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    low = hi - (1 - m_after) * size
    high = lo - m_before * size
    target = (lo + hi) / 2 - (m_before + 1 - m_after) / 2 * size
    limit = max(source - size, 0)
    target = np.clip(target, 0, limit)
    infeasible = (low > high) | (low > limit) | (high < 0)
    low, high = np.clip(low, 0, limit), np.clip(high, 0, limit)
    low = np.where(infeasible, target, low)
    high = np.where(infeasible, target, high)
    return low, high, target, infeasible


def solve_l1(low, high, target, deadband: float = 0.0, follow: float = 1.0, weights=WEIGHTS):
    """Path inside [low, high] minimising the L1 norm of its 1st, 2nd and 3rd differences.

    The result is made of holds, constant-speed moves and eases, as an operator would
    make them. `follow` penalises distance from the target beyond `deadband` pixels.
    """
    np = need("numpy")
    sparse = need("scipy.sparse", "scipy")
    optimize = need("scipy.optimize", "scipy")
    low, high, target = (np.asarray(v, float) for v in (low, high, target))
    n = len(target)
    if n == 0:
        return target
    # A single position that satisfies every frame needs no camera move at all.
    if low.max() <= high.min():
        return np.full(n, float(np.clip(np.median(target), low.max(), high.min())))

    identity = sparse.identity(n, format="csr")
    difference = identity
    blocks = []
    for order, weight in enumerate(weights, 1):
        if n <= order:
            break
        rows = n - order
        step = sparse.diags([-np.ones(rows), np.ones(rows)], [0, 1], shape=(rows, rows + 1), format="csr")
        difference = step @ difference
        blocks.append((difference, weight))
    slack_sizes = [d.shape[0] for d, _ in blocks] + [n]
    cost = np.concatenate([np.zeros(n)] + [np.full(d.shape[0], w) for d, w in blocks] + [np.full(n, follow)])

    rows, rhs = [], []
    for index, (matrix, offset) in enumerate([(d, 0) for d, _ in blocks] + [(identity, 1)]):
        for sign in (1, -1):
            parts = [sign * matrix]
            for other, size in enumerate(slack_sizes):
                parts.append(-sparse.identity(size) if other == index
                             else sparse.csr_matrix((matrix.shape[0], size)))
            rows.append(sparse.hstack(parts, format="csr"))
            # |D x| <= e, and |x - target| <= e + deadband for the follow term.
            rhs.append(sign * target + deadband if offset else np.zeros(matrix.shape[0]))
    bounds = np.zeros((len(cost), 2))
    bounds[:, 1] = np.inf
    bounds[:n, 0], bounds[:n, 1] = low, high
    result = optimize.linprog(cost, A_ub=sparse.vstack(rows, format="csc"), b_ub=np.concatenate(rhs),
                              bounds=bounds, method="highs")
    if not result.success:
        raise RuntimeError(f"path solver failed: {result.message}")
    return np.clip(result.x[:n], low, high)


def solve_gaussian(low, high, target, sigma: float):
    """Gaussian smoothing clamped to the bounds. Kept for comparison: clamping leaves kinks."""
    np = need("numpy")
    ndimage = need("scipy.ndimage", "scipy")
    smooth = ndimage.gaussian_filter1d(np.asarray(target, float), sigma, mode="nearest")
    return np.clip(smooth, low, high)


def fill_missing(boxes: list, max_lost: float = 0.2):
    """Interpolate frames with no detection; ends are held. Returns (array, lost fraction)."""
    np = need("numpy")
    known = [i for i, b in enumerate(boxes) if b is not None]
    lost = 1 - len(known) / len(boxes) if boxes else 1.0
    if not known:
        raise RuntimeError("subject was not found in any frame of a shot")
    if lost > max_lost:
        raise RuntimeError(f"subject lost in {lost:.0%} of a shot (limit {max_lost:.0%}); "
                           "change method, redraw --init, or supply --boxes")
    data = np.array([boxes[i] for i in known], float)
    frames = np.arange(len(boxes))
    return np.stack([np.interp(frames, known, data[:, c]) for c in range(4)], axis=1), lost


def median_filter_boxes(boxes, radius: int = 2):
    """Median over time removes single-frame detector spikes without lagging the subject."""
    np = need("numpy")
    if radius <= 0:
        return boxes
    padded = np.pad(boxes, ((radius, radius), (0, 0)), mode="edge")
    return np.stack([np.median(padded[i:i + 2 * radius + 1], axis=0) for i in range(len(boxes))])


def plan_path(boxes, cuts: list[int], src_w: int, src_h: int, ratio: Fraction,
              margins: reframe.Margins, smoother: str = "l1", deadband: float = 0.05,
              follow: float = 1.0, sigma: float = 12.0) -> dict:
    """Crop path for one ratio. Each shot (between cuts) is solved on its own."""
    np = need("numpy")
    cw, ch = reframe.max_crop(src_w, src_h, ratio)
    edges = [0, *sorted(c for c in set(cuts) if 0 < c < len(boxes)), len(boxes)]
    xs, ys = np.zeros(len(boxes)), np.zeros(len(boxes))
    infeasible = np.zeros(len(boxes), bool)
    for start, stop in zip(edges, edges[1:]):
        shot = boxes[start:stop]
        for axis, (size, crop, source, out, before, after) in enumerate((
            (2, cw, src_w, xs, margins.left, margins.right),
            (3, ch, src_h, ys, margins.top, margins.bottom),
        )):
            low, high, target, bad = axis_bounds(shot[:, axis], shot[:, axis] + shot[:, size],
                                                 crop, source, before, after)
            infeasible[start:stop] |= bad
            if smoother == "l1":
                out[start:stop] = solve_l1(low, high, target, deadband * crop, follow)
            elif smoother == "gaussian":
                out[start:stop] = solve_gaussian(low, high, target, sigma)
            else:
                out[start:stop] = target
    return {"crop": [cw, ch], "x": xs, "y": ys, "cuts": edges[1:-1], "infeasible": infeasible}


def path_metrics(x, y, cuts: list[int], fps: float, crop_w: int) -> dict:
    """Motion of the virtual camera, ignoring the jumps at cuts."""
    np = need("numpy")
    step = np.hypot(np.diff(x), np.diff(y))
    accel = np.hypot(np.diff(x, 2), np.diff(y, 2))
    for cut in cuts:
        step[cut - 1] = 0
        accel[max(cut - 2, 0):cut] = 0
    peak = float(step.max()) if len(step) else 0.0
    return {
        "max_speed_px_per_frame": round(peak, 3),
        "max_speed_widths_per_second": round(peak * fps / crop_w, 3),
        "max_acceleration_px_per_frame2": round(float(accel.max()) if len(accel) else 0.0, 3),
        "moving_fraction": round(float((step > 0.05).mean()) if len(step) else 0.0, 3),
    }


def check_path(boxes, x, y, crop, margins: reframe.Margins, tolerance: float = 2.0) -> list[int]:
    """Frames in which the subject intrudes into a margin by more than `tolerance` pixels."""
    return [i for i, b in enumerate(boxes)
            if reframe.violations(reframe.Box(*b), (x[i], y[i], *crop), margins, tolerance)]


# ---------------------------------------------------------------- subject finding

def read_boxes(path: Path, count: int) -> list:
    """{"frames": {"0": [x,y,w,h], "24": [...]}} (keyframes, interpolated) or
    {"boxes": [[x,y,w,h] or null, ...]} (one entry per frame)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if "boxes" in data:
        if len(data["boxes"]) != count:
            raise RuntimeError(f"{path}: {len(data['boxes'])} boxes for {count} frames")
        return data["boxes"]
    keys = sorted((int(k), v) for k, v in data["frames"].items())
    if not keys:
        raise RuntimeError(f"{path}: no keyframes")
    np = need("numpy")
    frames = np.arange(count)
    columns = [np.interp(frames, [k for k, _ in keys], [v[c] for _, v in keys]) for c in range(4)]
    return np.stack(columns, axis=1).tolist()


def detect_cuts(path: str, threshold: float = 0.5) -> tuple[list[int], int]:
    """Hard cuts by colour histogram distance between neighbouring frames, and frame count."""
    cv2 = need("cv2", "opencv-python-headless")
    capture = cv2.VideoCapture(path)
    cuts, previous, index = [], None, 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        hsv = cv2.cvtColor(cv2.resize(frame, (160, 90)), cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1, 2], None, [16, 4, 4], [0, 180, 0, 256, 0, 256])
        cv2.normalize(hist, hist, 1, 0, cv2.NORM_L1)
        if previous is not None and cv2.compareHist(previous, hist, cv2.HISTCMP_BHATTACHARYYA) > threshold:
            cuts.append(index)
        previous, index = hist, index + 1
    capture.release()
    if not index:
        raise RuntimeError(f"{path}: OpenCV could not read any frame")
    return cuts, index


def find_subject(path: str, method: str, cuts: list[int], init=None, hsv=None) -> list:
    """One [x, y, w, h] or None per frame."""
    cv2 = need("cv2", "opencv-python-headless")
    np = need("numpy")
    cv2.setRNGSeed(0)  # the MIL tracker samples at random
    capture = cv2.VideoCapture(path)
    boxes, index = [], 0
    tracker = template = None
    subtractor = None
    last = init
    anywhere = False  # after a cut the template is searched for in the whole frame
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if index in cuts:
            subtractor, anywhere = None, True
        box = None
        if method in ("colour", "motion"):
            if method == "colour":
                lower, upper = np.array(hsv[:3]), np.array(hsv[3:])
                converted = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                if lower[0] <= upper[0]:
                    mask = cv2.inRange(converted, lower, upper)
                else:  # hue wraps through 0 (reds)
                    mask = cv2.inRange(converted, lower, np.array([179, *upper[1:]])) | \
                        cv2.inRange(converted, np.array([0, *lower[1:]]), upper)
            else:
                if subtractor is None:
                    subtractor = cv2.createBackgroundSubtractorMOG2(history=120, varThreshold=25,
                                                                    detectShadows=False)
                mask = subtractor.apply(frame)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            largest = max(contours, key=cv2.contourArea, default=None)
            area = cv2.contourArea(largest) if largest is not None else 0
            frame_area = frame.shape[0] * frame.shape[1]
            if 0.0005 * frame_area < area < 0.6 * frame_area:
                box = list(cv2.boundingRect(largest))
        elif method == "mil":
            if index == 0:
                tracker = cv2.TrackerMIL_create()
                tracker.init(frame, tuple(int(v) for v in init))
                box = list(init)
            else:
                found, rect = tracker.update(frame)
                box = list(rect) if found else None
        elif method == "template":
            x, y, w, h = (int(v) for v in (last if last else init))
            if template is None:
                template = frame[y:y + h, x:x + w].copy()
                box = [x, y, w, h]
            else:
                pad = max(frame.shape[:2]) if anywhere else max(w, h) // 2
                x0, y0 = max(x - pad, 0), max(y - pad, 0)
                region = frame[y0:min(y + h + pad, frame.shape[0]), x0:min(x + w + pad, frame.shape[1])]
                if region.shape[0] >= h and region.shape[1] >= w:
                    scores = cv2.matchTemplate(region, template, cv2.TM_CCOEFF_NORMED)
                    _, best, _, where = cv2.minMaxLoc(scores)
                    if best >= 0.5:
                        box = [x0 + where[0], y0 + where[1], w, h]
                        anywhere = False
        if box is not None:
            last = box
        boxes.append(box)
        index += 1
    capture.release()
    return boxes


# ---------------------------------------------------------------- rendering

def sendcmd_script(x, y, fps: Fraction) -> str:
    """Commands for FFmpeg's sendcmd filter; positions are rounded to even pixels (4:2:0)."""
    lines, previous = [], None
    for n, (px, py) in enumerate(zip(x, y)):
        position = (2 * int(math.floor(px / 2 + 0.5)), 2 * int(math.floor(py / 2 + 0.5)))
        if position != previous:
            # Half a frame early, so rounding of timestamps cannot delay the command.
            start = max(0.0, (n - 0.5) / float(fps))
            lines.append(f"{start:.6f} crop x {position[0]}, crop y {position[1]};")
            previous = position
    return "\n".join(lines) + "\n"


def render_ffmpeg(source: str, out: Path, x, y, crop, size, info: dict, crf: int = 18,
                  preset: str = "medium") -> None:
    commands = out.with_suffix(".cmd")
    commands.write_text(sendcmd_script(x, y, info["fps"]), encoding="utf-8")
    first = (2 * int(math.floor(x[0] / 2 + 0.5)), 2 * int(math.floor(y[0] / 2 + 0.5)))
    # The command file is referred to by name (cwd) so no path needs filter escaping.
    graph = (f"setpts=PTS-STARTPTS,sendcmd=f={commands.name},"
             f"crop={crop[0]}:{crop[1]}:{first[0]}:{first[1]}:exact=1,"
             f"scale={size[0]}:{size[1]}:flags=lanczos,setsar=1{media.to_limited(info)},"
             f"setpts=PTS+{info['video_offset']}/TB")  # keep a late picture in sync with its sound
    media.run([media.tool("ffmpeg"), "-v", "error", "-y", "-i", str(Path(source).resolve()),
               "-vf", graph, "-map", "0:v:0", "-map", "0:a:0?", *media.x264_args(crf, preset),
               "-fps_mode", "passthrough", "-c:a", "aac", "-b:a", "192k", out.name],
              cwd=out.parent)


def render_subpixel(source: str, out: Path, x, y, crop, size, info: dict, crf: int = 18,
                    preset: str = "medium") -> None:
    """Move the window by fractions of a pixel. Frames travel as YUV 4:4:4, so there is no
    RGB round trip and no colour-matrix guess."""
    cv2 = need("cv2", "opencv-python-headless")
    np = need("numpy")
    ffmpeg = media.tool("ffmpeg")
    w, h = info["width"], info["height"]
    pixel = "yuvj444p" if media.full_range(info) else "yuv444p"
    fps = str(info["fps"])
    decode = subprocess.Popen([ffmpeg, "-v", "error", "-i", source, "-map", "0:v:0",
                               "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", pixel, "-"], stdout=subprocess.PIPE)
    encode = subprocess.Popen(
        [ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pixel, "-s", f"{size[0]}x{size[1]}",
         "-r", fps, "-i", "-", "-i", source,
         "-map", "0:v:0", "-map", "1:a:0?", "-fps_mode", "passthrough",
         "-vf", media.setparams(info) + f"setsar=1{media.to_limited(info)},setpts=PTS+{info['video_offset']}/TB",
         *media.x264_args(crf, preset), "-c:a", "aac", "-b:a", "192k", str(out)],
        stdin=subprocess.PIPE)
    shrink = size[0] < crop[0]
    try:
        for n in range(len(x)):
            raw = decode.stdout.read(w * h * 3)
            if len(raw) < w * h * 3:
                raise RuntimeError(f"decoder stopped at frame {n} of {len(x)}")
            planes = np.frombuffer(raw, np.uint8).reshape(3, h, w)
            shift = np.float32([[1, 0, x[n]], [0, 1, y[n]]])
            for plane in planes:
                window = cv2.warpAffine(plane, shift, (crop[0], crop[1]),
                                        flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                                        borderMode=cv2.BORDER_REPLICATE)
                scaled = cv2.resize(window, (size[0], size[1]),
                                    interpolation=cv2.INTER_AREA if shrink else cv2.INTER_LANCZOS4)
                encode.stdin.write(scaled.tobytes())
    finally:
        encode.stdin.close()
        decode.stdout.close()
        decode.wait()
        encode.wait()
    if encode.returncode:
        raise RuntimeError("ffmpeg encode failed")


def contact_sheet(source: str, out: Path, boxes, x, y, crop, count: int = 12) -> None:
    """Evenly spaced source frames with the subject box (green) and crop window (amber).

    The margin check only knows the detected box. This is how a drifting tracker is caught.
    """
    cv2 = need("cv2", "opencv-python-headless")
    np = need("numpy")
    wanted = [int(round(v)) for v in np.linspace(0, len(boxes) - 1, count)]
    capture, tiles, index = cv2.VideoCapture(source), {}, 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if index in wanted:
            thick = max(2, frame.shape[1] // 320)
            bx, by, bw, bh = (int(v) for v in boxes[index])
            cv2.rectangle(frame, (bx, by), (bx + bw, by + bh), (80, 220, 80), thick)
            left, top = int(round(x[index])), int(round(y[index]))
            cv2.rectangle(frame, (left, top), (left + crop[0] - 1, top + crop[1] - 1), (0, 190, 255), thick)
            tile = cv2.resize(frame, (320, round(320 * frame.shape[0] / frame.shape[1])),
                              interpolation=cv2.INTER_AREA)
            cv2.putText(tile, str(index), (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            tiles[index] = tile
        index += 1
    capture.release()
    ordered = [tiles[i] for i in wanted if i in tiles]
    while len(ordered) % 3:
        ordered.append(np.zeros_like(ordered[0]))
    sheet = np.vstack([np.hstack(ordered[i:i + 3]) for i in range(0, len(ordered), 3)])
    ok, encoded = cv2.imencode(".jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    out.write_bytes(encoded.tobytes())


# ---------------------------------------------------------------- command line

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--ratios", nargs="+", default=["9:16"], help="e.g. 9:16 4:5 1:1=1080x1080")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--method", choices=("colour", "motion", "mil", "template"))
    group.add_argument("--boxes", type=Path, help="subject boxes from any detector or hand keyframes")
    parser.add_argument("--init", nargs=4, type=float, metavar=("X", "Y", "W", "H"), help="for mil, template")
    parser.add_argument("--hsv", nargs=6, type=int, metavar=("H0", "S0", "V0", "H1", "S1", "V1"),
                        help="for colour; OpenCV ranges H 0-179, S and V 0-255")
    parser.add_argument("--margins", nargs=4, type=float, default=[0.08] * 4, metavar=("L", "T", "R", "B"))
    parser.add_argument("--cuts", nargs="*", type=int, help="first frame of every new shot; replaces detection, so list them all")
    parser.add_argument("--smoother", choices=("l1", "gaussian", "none"), default="l1")
    parser.add_argument("--deadband", type=float, default=0.05, help="fraction of crop width ignored by follow")
    parser.add_argument("--follow", type=float, default=1.0, help="pull towards the centred framing")
    parser.add_argument("--sigma", type=float, default=12.0, help="frames, for the gaussian smoother")
    parser.add_argument("--renderer", choices=("subpixel", "ffmpeg", "none"), default="subpixel")
    parser.add_argument("--max-lost", type=float, default=0.2)
    parser.add_argument("--crf", type=int, default=18)
    args = parser.parse_args(argv)
    if args.method in ("mil", "template") and not args.init:
        parser.error(f"--method {args.method} needs --init X Y W H")
    if args.method == "colour" and not args.hsv:
        parser.error("--method colour needs --hsv")

    try:
        info = media.probe(args.source)
        if info["sar"] != 1:
            raise RuntimeError(f"source pixels are not square (SAR {info['sar']}); conform first: "
                               "-vf scale=trunc(iw*sar/2)*2:ih,setsar=1")
        if info["variable_rate"]:
            raise RuntimeError("variable frame rate source; conform first: -fps_mode cfr -r <rate>")
        if info["rotation"]:
            raise RuntimeError("source carries rotation metadata; bake it in first by re-encoding with ffmpeg")
        if info["interlaced"]:
            raise RuntimeError("interlaced source; deinterlace first: -vf bwdif=mode=send_frame")
        if info["color_transfer"] in media.HDR_TRANSFERS and args.renderer != "none":
            raise RuntimeError("HDR source; tone map to SDR or use an HDR-aware pipeline first")
        cuts, count = detect_cuts(args.source)
        if args.cuts is not None:
            cuts = args.cuts
        if args.boxes:
            raw = read_boxes(args.boxes, count)
        else:
            raw = find_subject(args.source, args.method, cuts, args.init, args.hsv)
        edges = [0, *sorted(c for c in cuts if 0 < c < count), count]
        parts, lost = [], []
        for start, stop in zip(edges, edges[1:]):
            try:
                filled, fraction = fill_missing(raw[start:stop], args.max_lost)
            except RuntimeError as problem:
                raise RuntimeError(f"frames {start} to {stop - 1}: {problem}") from problem
            parts.append(median_filter_boxes(filled))
            lost.append(round(fraction, 3))
        boxes = need("numpy").concatenate(parts)
        margins = reframe.Margins(*args.margins)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        report = {"source": Path(args.source).name, "frames": count, "fps": str(info["fps"]),
                  "cuts": cuts, "lost_fraction_per_shot": lost, "smoother": args.smoother, "outputs": []}
        for name, out_w, out_h in (reframe.parse_target(t) for t in args.ratios):
            path = plan_path(boxes, cuts, info["width"], info["height"], Fraction(out_w, out_h), margins,
                             args.smoother, args.deadband, args.follow, args.sigma)
            x, y, crop = path["x"], path["y"], path["crop"]
            if args.renderer == "ffmpeg":
                np = need("numpy")
                used_x, used_y = 2 * np.floor(x / 2 + 0.5), 2 * np.floor(y / 2 + 0.5)
            else:
                used_x, used_y = x, y
            broken = check_path(boxes, used_x, used_y, crop, margins)
            stem = f"{Path(args.source).stem}_{name.replace(':', 'x')}"
            (args.out_dir / f"{stem}.path.json").write_text(json.dumps({
                "width": out_w, "height": out_h, "crop": crop, "fps": str(info["fps"]),
                "x": [round(float(v), 3) for v in x], "y": [round(float(v), 3) for v in y],
                "subject": [[round(float(v), 1) for v in b] for b in boxes]}), encoding="utf-8")
            contact_sheet(args.source, args.out_dir / f"{stem}_check.jpg", boxes, x, y, crop)
            video = args.out_dir / f"{stem}.mp4"
            if args.renderer == "ffmpeg":
                render_ffmpeg(args.source, video, x, y, crop, (out_w, out_h), info, args.crf)
            elif args.renderer == "subpixel":
                render_subpixel(args.source, video, x, y, crop, (out_w, out_h), info, args.crf)
            report["outputs"].append({
                "ratio": name, "size": [out_w, out_h], "crop": crop,
                "upscale": round(out_w / crop[0], 3),
                "static": bool(len(set(zip(x.round(2), y.round(2)))) <= len(cuts) + 1),
                "margin_violation_frames": len(broken), "first_violations": broken[:10],
                **path_metrics(x, y, path["cuts"], float(info["fps"]), crop[0]),
                "video": None if args.renderer == "none" else video.name,
            })
        (args.out_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
    except (RuntimeError, ValueError, OSError, KeyError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    return 2 if any(o["margin_violation_frames"] for o in report["outputs"]) else 0


if __name__ == "__main__":
    sys.exit(main())
