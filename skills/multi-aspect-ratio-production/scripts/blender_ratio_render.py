"""Per-ratio camera and resolution overrides for one Blender shot.

  blender -b -t 4 --python-exit-code 1 --python blender_ratio_render.py -- \\
      --blend shot.blend --config ratios.json --out-dir renders --render

For each ratio the camera position stays put (same perspective); only resolution,
focal length, lens shift and, if asked, f-number change. Every ratio is verified by
projecting the subject's vertices through Blender's own camera model.

Modes: keep-height, keep-width, fit-subject, camera (use a camera you composed).
Exit codes: 0 success, 1 bad input, 2 the subject breaks the margins in some ratio.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import camera_fit  # noqa: E402

try:
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
except ImportError:  # --help and tests run without Blender
    bpy = None

FRAMING = {"lens", "angle", "shift_x", "shift_y", "sensor_width", "sensor_height", "sensor_fit", "dof.aperture_fstop"}
MODES = ("keep-height", "keep-width", "fit-subject", "camera")


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     prog="blender -b --python blender_ratio_render.py --")
    parser.add_argument("--config", type=Path, help="see templates/blender-ratios.json")
    parser.add_argument("--blend", type=Path, help="file to open (default: the current file)")
    parser.add_argument("--out-dir", type=Path, default=Path("renders"))
    parser.add_argument("--render", action="store_true", help="render stills; otherwise only report")
    parser.add_argument("--animation", action="store_true",
                        help="render the scene's frame range as PNG sequences, and check margins on all of it")
    parser.add_argument("--only", nargs="*", help="ratio names")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--percentage", type=int, default=100)
    parser.add_argument("--save-blend", action="store_true", help="save one .blend per ratio")
    args = parser.parse_args(argv)
    if not args.config:
        parser.error("--config is required")
    return args


def validate_config(config: dict) -> dict:
    if not config.get("ratios"):
        raise ValueError("config needs a 'ratios' list")
    for ratio in config["ratios"]:
        name = ratio.get("name")
        if not name or Path(name).name != name:
            raise ValueError(f"ratio needs a plain name, got {name!r}")
        if ratio.get("mode") not in MODES:
            raise ValueError(f"{name}: mode must be one of {', '.join(MODES)}")
        width, height = ratio["size"]
        if width % 2 or height % 2:
            raise ValueError(f"{name}: {width}x{height} has an odd side")
        if ratio["mode"] == "camera" and not ratio.get("camera"):
            raise ValueError(f"{name}: mode camera needs 'camera'")
    if any(r["mode"] == "fit-subject" for r in config["ratios"]) and not config.get("subject"):
        raise ValueError("fit-subject needs a 'subject' list of object names")
    return config


def animated_framing(data) -> list:
    """Animated or driven camera properties that a per-ratio override would fight with."""
    animation = data.animation_data
    if not animation:
        return []
    curves = list(animation.drivers)
    action = animation.action
    if action and hasattr(action, "fcurves"):  # Blender 4.x
        curves += list(action.fcurves)
    elif action:
        from bpy_extras.anim_utils import action_get_channelbag_for_slot

        bag = action_get_channelbag_for_slot(action, animation.action_slot)
        curves += list(bag.fcurves) if bag else []
    return sorted({c.data_path for c in curves} & FRAMING)


def subject_points(scene, names):
    """World-space vertices of the evaluated subject objects at the current frame."""
    graph = bpy.context.evaluated_depsgraph_get()
    points = []
    for name in names:
        obj = scene.objects.get(name)
        if obj is None:
            raise ValueError(f"subject object {name!r} is not in the scene")
        evaluated = obj.evaluated_get(graph)
        if obj.type in {"MESH", "CURVE", "SURFACE", "FONT", "META"}:
            mesh = evaluated.to_mesh()
            points += [evaluated.matrix_world @ v.co for v in mesh.vertices]
            evaluated.to_mesh_clear()
        else:
            raise ValueError(f"{name!r} is a {obj.type}; list mesh, curve or text objects")
    if not points:
        raise ValueError("subject objects have no geometry")
    return points


def tangent_points(camera, world_points):
    inverse = camera.matrix_world.normalized().inverted()
    local = [inverse @ p for p in world_points]
    behind = sum(1 for p in local if p.z >= 0)
    if behind:
        raise ValueError(f"{behind} subject vertices are behind the camera")
    return [(p.x / -p.z, p.y / -p.z) for p in local]


def measured_margins(scene, camera, world_points):
    """[left, top, right, bottom] from Blender's projection (0 to 1 across the frame)."""
    view = [world_to_camera_view(scene, camera, p) for p in world_points]
    xs, ys = [v.x for v in view], [v.y for v in view]
    return [min(xs), 1 - max(ys), 1 - max(xs), min(ys)]


def run(args) -> int:
    config = validate_config(json.loads(args.config.read_text(encoding="utf-8")))
    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=str(args.blend.resolve()))
    scene = bpy.context.scene
    base_name = config.get("camera") or (scene.camera and scene.camera.name)
    base = scene.objects.get(base_name) if base_name else None
    if base is None or base.type != "CAMERA":
        raise ValueError("no base camera: set 'camera' in the config or a scene camera")
    if base.data.type != "PERSP":
        raise ValueError("only perspective cameras are supported")
    source = (scene.render.resolution_x, scene.render.resolution_y)
    data = base.data
    saved = {k: getattr(data, k) for k in ("lens", "sensor_width", "sensor_height", "sensor_fit",
                                           "shift_x", "shift_y")}
    saved_fstop = data.dof.aperture_fstop
    whole = list(range(scene.frame_start, scene.frame_end + 1, scene.frame_step))
    frames = whole if config.get("frames") == "all" else config.get("frames") or [scene.frame_current]
    checked = whole if args.animation else frames
    subject = config.get("subject") or []
    animated = animated_framing(data)
    if animated and any(r["mode"] != "camera" for r in config["ratios"]):
        raise ValueError(f"the camera's {', '.join(animated)} is animated; use mode 'camera' with a camera per ratio")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    report, failed = [], False
    for ratio in config["ratios"]:
        if args.only and ratio["name"] not in args.only:
            continue
        for key, value in saved.items():
            setattr(data, key, value)
        data.dof.aperture_fstop = saved_fstop
        size = tuple(ratio["size"])
        margins = ratio.get("margins", [0.05] * 4)
        render = scene.render
        render.resolution_x, render.resolution_y = size
        render.resolution_percentage = args.percentage
        render.pixel_aspect_x = render.pixel_aspect_y = 1.0
        render.use_border = False

        camera = base
        original = camera_fit.frame_of(saved["lens"], saved["sensor_width"], saved["sensor_height"],
                                       saved["sensor_fit"], saved["shift_x"], saved["shift_y"], source)
        frame = None
        if ratio["mode"] == "camera":
            camera = scene.objects.get(ratio["camera"])
            if camera is None or camera.type != "CAMERA":
                raise ValueError(f"camera {ratio['camera']!r} not found")
        elif ratio["mode"] == "keep-width":
            frame = camera_fit.keep_width(original, size)
        elif ratio["mode"] == "keep-height":
            frame = camera_fit.keep_height(original, size)
        else:
            points = []
            for number in frames:  # one static framing that holds the subject in every listed frame
                scene.frame_set(number)
                points += tangent_points(base, subject_points(scene, subject))
            frame = camera_fit.fit_subject(points, size, margins)

        if frame is not None:
            for key, value in camera_fit.camera_for(frame, saved["sensor_width"]).items():
                setattr(data, key, value)
            if data.dof.use_dof:
                data.dof.aperture_fstop = camera_fit.matching_fstop(
                    saved_fstop, saved["lens"], data.lens, original, frame, ratio.get("dof", "keep-aperture"))
        scene.camera = camera

        entry = {"name": ratio["name"], "size": list(size), "mode": ratio["mode"], "camera": camera.name,
                 "lens": round(camera.data.lens, 3), "shift": [round(camera.data.shift_x, 5),
                                                               round(camera.data.shift_y, 5)],
                 "sensor_fit": camera.data.sensor_fit}
        if camera.data.dof.use_dof:
            entry["fstop"] = round(camera.data.dof.aperture_fstop, 3)
        if subject:
            worst = [1.0] * 4
            for number in checked:
                scene.frame_set(number)
                found = measured_margins(scene, camera, subject_points(scene, subject))
                worst = [min(a, b) for a, b in zip(worst, found)]
            entry["subject_margins"] = [round(v, 4) for v in worst]
            entry["within_margins"] = all(v >= m - 0.002 for v, m in zip(worst, margins))
            failed |= not entry["within_margins"]

        if args.save_blend:
            bpy.ops.wm.save_as_mainfile(filepath=str((args.out_dir / f"{ratio['name']}.blend").resolve()),
                                        copy=True)
        if args.render or args.animation:
            if hasattr(render.image_settings, "media_type"):  # Blender 5: PNG is refused while set to video
                render.image_settings.media_type = "IMAGE"
            render.image_settings.file_format = "PNG"
            if render.engine == "CYCLES":
                scene.cycles.samples = args.samples
                scene.cycles.use_denoising = True
            entry["files"] = []
        if args.animation:
            render.filepath = str((args.out_dir / ratio["name"] / f"{ratio['name']}_####").resolve())
            bpy.ops.render.render(animation=True)
            entry["files"] = [f"{ratio['name']}/{ratio['name']}_{n:04d}.png" for n in whole]
        elif args.render:
            for number in frames:
                scene.frame_set(number)
                target = args.out_dir / f"{ratio['name']}_{number:04d}.png"
                render.filepath = str(target.resolve())
                bpy.ops.render.render(write_still=True)
                entry["files"].append(target.name)
        report.append(entry)

    (args.out_dir / "ratios-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 2 if failed else 0


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = parse_args(argv)
    if bpy is None:
        print("error: run this inside Blender (see --help)", file=sys.stderr)
        return 1
    try:
        return run(args)
    except (ValueError, KeyError, OSError, RuntimeError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
