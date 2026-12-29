---
name: multi-aspect-ratio-production
description: "Deliver 16:9, 9:16, 1:1 and 4:5 from one production: safe areas, protected framing, subject-tracked reframing, crop, pad and scale maths, Blender per-ratio cameras, responsive Remotion layouts, one Bloodshot film in several shapes, batch export. Use when a vertical or square cut loses product, faces or text, a reframe jitters, or output is stretched or soft. Not for platform ad specs (social-media-advertising), codecs (ffmpeg-production) or brand rules (brand-identity-consistency)."
---

# Multi Aspect Ratio Production

Requires: Python 3.10+; FFmpeg and ffprobe for video; NumPy, SciPy and opencv-python-headless for tracking; Pillow for PNG guides. Blender 5.x for per-ratio renders and Node.js with Remotion 4 or a Bloodshot checkout for layouts, each only if used.

Produce every delivery ratio as a composed frame, not as the leftover of a crop. The core
principle: decide what must survive in each ratio before shooting, rendering or coding, then use
the earliest stage that can still change the picture. Re-render beats re-layout, re-layout beats
a tracked crop, a tracked crop beats padding, and every one of them beats a blind centre crop.

## Settle first

Inspect: master size, frame rate, sample aspect ratio, rotation flag, colour tags (`ffprobe`);
whether the source is a finished video, footage, a 3D scene or code; where text and logos are
baked into pixels.

Ask only if unknown: which ratios and pixel sizes; which placements (they set the guide
margins); what is priority 1 in each shot; whether clean (textless) masters exist.
Fill in `templates/reframe-brief.md` for anything longer than one shot.

## Choose the approach

| Situation | Use | Avoid |
|---|---|---|
| 3D scene still available | Camera per ratio: `scripts/blender_ratio_render.py` | Cropping the 16:9 render |
| Titles and graphics in code | One component, layout from frame size | Scaling the 16:9 layout |
| A Bloodshot film | One film, a setting picks canvas and layout, one render per shape: `references/workflows.md` section 4 | Cropping the wide render |
| Planning a shoot or render once | Open matte canvas and protected centre (`reframe.py canvas`, `protect`) | Composing edge to edge |
| Finished video, static subject | Subject crop: `reframe.py plan` | Centre crop on faith |
| Finished video, moving subject | Tracked path: `scripts/track_crop.py` | Keyframing by eye, or following the detector frame by frame |
| Two subjects wider than the crop | Pad (blur or brand colour), or cut between them | Slicing through both |
| Baked-in text or wide graphics | Rebuild from the clean master; else pad | Cropping through words |

Centre crops of a 16:9 master keep this share of its width: 9:16 31.6%, 4:5 45%, 1:1 56%.
From 1920x1080 a 9:16 delivery is enlarged 1.78 times; use a 3840x2160 master or a re-render.

## Workflow

1. **List deliverables** with exact even pixel sizes, frame rate and guide profile.
   Exit: a job file or table with no "TBC" rows.
2. **Protect** per shot: box the priority 1 elements in square source pixels.
   Exit: `reframe.py plan` returns 0, or each failing ratio has a chosen remedy.
3. **Compose or reframe** by the table above. Solve each shot separately; never smooth a path
   across a cut. If shots need different methods, split at the cuts, export each and join as in
   `references/workflows.md` section 2. Exit: no margin violations in the script report.
4. **Look.** Open the check sheet (`*_check.jpg`) or a guide composite for every ratio. The
   scripts verify the box they were given, not the picture. Exit: every sheet inspected.
5. **Lay out text** inside the graphics-safe rectangle of that ratio, re-breaking lines rather
   than shrinking type; burn in with an `overlay` PNG or the code route. Exit: `safe_areas.py check`
   returns 0 and the words are legible over every shot.
6. **Export and verify** with `scripts/export_ratios.py`. Exit: every `problems` list in
   `manifest.json` is empty. A Bloodshot film skips this script: render it once per shape and check
   each file with `film-render-check`.
7. **Watch each file once at phone size**, sound on. Exit: signed off per ratio.

## Rules and reasons

- Work in square pixels. Scale by SAR first, or a 1440x1080 anamorphic master is cropped 25% wrong.
- Use display dimensions. A quarter-turn rotation flag (90 or 270 degrees, not 180) swaps
  width and height, and FFmpeg rotates on decode.
- Keep output sides even. libx264 with yuv420p refuses 607x1080.
- FFmpeg `crop` rounds positions to the chroma grid unless `exact=1` (13 became 12 in testing).
- Even-pixel positions turn a 0.5 px per frame pan into steps of 0, 2, 0, 0, 0, 2. Use the
  sub-pixel renderer for slow moves.
- Label raw frames with `setparams`, not output `-colorspace`: on untagged frames FFmpeg 9
  converts the matrix and shifts colour.
- A virtual camera holds, moves at constant speed, and eases. Smooth with a path solver that
  produces holds; a moving average drifts in almost every frame.
- In Blender, `sensor_fit` AUTO gives `sensor_width` to the longer side, so merely changing to
  1080x1920 turns a 39.6 degree horizontal view into 22.9. Choose keep-height, keep-width or
  fit-subject deliberately.
- Reframe in 3D with focal length and lens shift from a fixed camera position: perspective and
  product shape stay identical in every ratio. Re-check depth of field; blur changes with lens.
- Safe margins are per ratio and per placement. EBU R 95 and SMPTE ST 2046-1 describe 16:9
  television; vertical interface zones are platform figures that change, so take current ones
  from the platform and date them.

## Failure, cause, fix

| Failure | Cause | Fix |
|---|---|---|
| Stretched faces | SAR or rotation ignored, or scale without crop | Plan from `ffprobe` display size; use the planned filter chain |
| Soft vertical cut | 1.78x enlargement from HD | UHD master, or re-render 9:16 |
| Frame swims or breathes | Following raw detections | L1 path with deadband; median-filter boxes |
| Whip between two positions | Path solved across a cut | `--cuts` with every cut listed; it replaces detection |
| Subject half out, report clean | Tracker drifted | Check sheet; switch method or supply `--boxes` |
| Call to action under interface | One margin used for all ratios | Per-ratio graphics profile |
| Pillarboxes inside letterboxes | Padding an already padded master | Start from the clean master |

## Acceptance criteria

- Every file has the planned size, SAR 1:1, source frame rate and frame count, expected audio.
- Priority 1 elements are inside the action margins in every frame of every ratio.
- All text and logos are inside the graphics margins of that ratio.
- Enlargement is at most 1.25, or the softness was reviewed and accepted in writing.
- No window movement in shots whose subject stays within the margins of one position.
- No movement or jump other than at a cut that the editor did not intend.

## Scripts

Video sources for tracking must be constant frame rate, square pixels, progressive, SDR.

Before running a command, here or in the examples, replace a leading `scripts/` or
`templates/` with the full path of that folder beside this SKILL.md. Run a bundled example from a copy of
the `examples/` folder in the project, because it can write beside its own files. The person's inputs and all outputs
stay in their own project folder. Where `python` is not found, use `python3`.

```bash
python "scripts/reframe.py" plan --source 3840x2160 --subject 1500 500 800 1200
python "scripts/reframe.py" protect --source 3840x2160 --ratios 16:9 9:16 4:5
python "scripts/safe_areas.py" draw --size 1080x1920 --profile vertical-social-house --on frame.png --out guides.png
python "scripts/track_crop.py" in.mp4 --method template --init 800 300 260 500 --ratios 9:16 4:5 --out-dir tracked
python "scripts/export_ratios.py" deliverables.json --out-dir delivery
python "scripts/camera_fit.py" --lens 50 --from 1920x1080 --to 1080x1920
blender -b -t 4 --disable-autoexec --python-exit-code 1 --python "scripts/blender_ratio_render.py" -- --blend shot.blend --config ratios.json --out-dir plates --render
```

Replace `--render` with `--animation` to render the scene's frame range instead of stills.

If a script exits with an error, report its own message.

## Read when

| File | Open it when |
|---|---|
| `references/fundamentals.md` | Calculating crops, pads, scales, safe rectangles or fields of view |
| `references/workflows.md` | Running a live-action, 3D, code or finished-video job end to end |
| `references/advanced-techniques.md` | Path solving, saliency, multiple subjects, open matte, depth of field |
| `references/troubleshooting.md` | An output looks wrong or a script stops |
| `references/quality-control.md` | Before sign-off |
| `references/compatibility.md` | Checking versions, or using tools other than those tested |
| `references/sources.md` | Verifying a figure or citing a standard |
| `templates/deliverables.json`, `templates/blender-ratios.json`, `templates/safe-areas.json`, `templates/reframe-brief.md` | Starting a job |
| `examples/basic/README.md` | A single still or locked-off shot |
| `examples/intermediate/README.md` | A moving subject, batch export |
| `examples/advanced/README.md` | A 3D product shot with a responsive Remotion layout |

## Related skills

If one is not installed, say what falls to it and carry on with the basics.

- `social-media-advertising`: placement specifications and current interface zones.
- `ffmpeg-production`: encoding presets, loudness handling in delivery, HDR.
- `cinematic-storyboarding`: planning protected framing shot by shot.
- `brand-identity-consistency`: logo clear space, colours and type across ratios.
- `film-shot-list`, `film-render-check`: stills to approve, and checks on each file, for a Bloodshot film.
- `render-optimisation`: the cost of rendering several ratios.

Adapted from https://github.com/cbevss/claude-multi-aspect-ratio-production at commit 3223becb1942cae0c851ac5930e7ce0eeee383bc, MIT License (see `LICENSE`).
