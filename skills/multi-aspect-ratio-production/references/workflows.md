# Workflows

## 1. Before anything is shot or rendered

1. Agree ratios, sizes, placements and who signs off each.
2. Storyboard the narrowest and the widest ratio for every shot; mark priority 1 elements.
3. Decide per shot: protected centre (cheap, compromised), open matte (one render, several
   crops) or camera per ratio (best, one render per ratio).
4. Camera crews: shoot wider or higher resolution than the hero ratio, frame guides for the
   narrowest ratio on the monitor, and record a textless clean take.

Decision point: if the subject travels further than the narrowest crop's safe width and the
move matters, give that ratio its own framing now. Tracking later cannot recover pixels that
were never framed.

## 2. Finished video or footage

1. `ffprobe -v error -show_streams in.mp4`: size, SAR, rotation, frame rate, transfer.
2. Conform anything unusual first: square pixels, constant frame rate, baked rotation, SDR.

   Use the source's own frame rate for `-r`; 25 is an example.

   ```bash
   ffmpeg -i in.mov -vf "scale=trunc(iw*sar/2)*2:ih,setsar=1" -fps_mode cfr -r 25 -c:v libx264 -crf 14 -c:a copy conformed.mp4
   ```
3. Split the edit into shots and classify each: still subject (`reframe.py plan`), moving subject
   (`track_crop.py`), too wide (pad), baked text (rebuild).
4. Track with the cheapest method that holds: colour key, template, MIL from a drawn box, then
   external detector boxes through `--boxes` for faces and people.
   `template` and `mil` start from one drawn box in frame 0. After a cut `template` searches the
   whole frame again; `mil` does not, so give it one shot at a time.
5. Check `report.json`: `cuts` match the edit, `lost_fraction_per_shot` is small,
   `margin_violation_frames` is 0.
6. Inspect `*_check.jpg`. A green box off the subject invalidates the numbers.
7. Export with a job file; read `manifest.json`.

Cutting between two speakers is often better than one window drifting between them: give
`--boxes` with a step at the chosen frame and pass that frame in `--cuts`, together with every real
cut, because `--cuts` replaces detection.

### An edit whose shots need different methods

Most finished spots do: one shot tracks, one pads, one is static. Split at the cuts, treat each
shot as its own source, then join. Frames 75 and 150 stand for the first frame of shots two and
three; `shots/` and `cut/` must exist.

```bash
ffmpeg -i spot.mp4 -map 0:v:0 -an -c:v libx264 -crf 12 -force_key_frames "expr:eq(n,75)+eq(n,150)" -f segment -segment_frames 75,150 -reset_timestamps 1 shots/shot_%02d.mp4
```

Give each output its own `source` in the job file (there is no job-level source to set):

```json
{"outputs": [
  {"name": "s0_9x16", "source": "shots/shot_00.mp4", "size": [1080, 1920], "mode": "path", "path_file": "tracked/shot_00_9x16.path.json"},
  {"name": "s1_9x16", "source": "shots/shot_01.mp4", "size": [1080, 1920], "mode": "fit-blur"},
  {"name": "s2_9x16", "source": "shots/shot_02.mp4", "size": [1080, 1920], "mode": "subject", "subject": [1250, 450, 300, 280]}
]}
```

Join without re-encoding, taking the sound from the untouched master. `cut/list.txt` holds one
`file 's0_9x16.mp4'` line per shot, in order:

```bash
ffmpeg -f concat -i cut/list.txt -i spot.mp4 -map 0:v:0 -map 1:a:0 -c copy textless_9x16.mp4
```

Check that the frame count equals the master's. Do not split the audio: every AAC join adds a gap.

### Titles for the ratio

1. Write the element boxes to a layout file and run `safe_areas.py check`.
2. Draw titles and logo as an RGBA PNG of exactly the output size (another size is refused).
3. Export with `"mode": "master"`, `"master": "textless_9x16.mp4"`, `"overlay": "titles_9x16.png"`.
   The overlay stays for the whole file, so export timed titles per shot, or use the code route.
4. Check contrast in every shot. Reframing and padding change what is behind the words.

### Boxes from a detector

`--boxes` accepts one entry per frame (`{"boxes": [[x,y,w,h], null, ...]}`) or keyframes
(`{"frames": {"0": [..], "48": [..]}}`). Any detector that returns pixel rectangles works, for
example MediaPipe Face Detector, whose `boundingBox` is in pixels. Union the boxes of everything
that must stay, then grow faces to include hair and shoulders before passing them in.

## 3. 3D scene

1. Fix animation and composition in the hero ratio.
2. List the subject objects in a config (`templates/blender-ratios.json`) with margins per
   ratio, derived from the layout that will sit on top where there is one.
3. Run without `--render` and read the report: lens, shift, f-number, measured margins.
4. Render one still per ratio at 50%. Check set edges: a taller or wider view can reveal the end
   of a sweep, a light or an unbuilt side. Extend the set, do not crop.
5. `frames` in the config lists the frames whose subject extents are combined into one static
   framing: include every extreme of the animation, or write `"frames": "all"`.
6. Render sequences with `--animation` (scene frame range, one PNG folder per ratio). It measures
   the margins on every frame in the range and exits 2 if any breaks them.

Use mode `camera` when a ratio needs a different angle, not only different framing.

## 4. Code-driven graphics

### Remotion

1. One component. Read `width` and `height` from `useVideoConfig()`.
2. Register one `<Composition>` per ratio with the same component, or set dimensions from props
   in `calculateMetadata`.
3. Put all geometry in a pure function of width, height and safe margins, and test it.
4. Size type from the short side so it reads the same on the same screen.
5. Render stills of every ratio with guides on before rendering video.

### Bloodshot

One film source, one setting, one render per shape. Run the commands from the Bloodshot checkout.

1. Add a setting that names the shape. The film reads it where it reads its other settings:

   ```blood
   let shape = params.choice(bloodshot.ChoiceParam {
       name: "shape", initial: "wide", choices: ["wide", "tall"]
   })?
   ```

   `params` is the film's `bloodshot.FilmParams`, and the film's `main` starts through
   `bloodshot.run_parametric_cli`. `src/examples/flagship/celadon.blood` in the checkout shows the whole
   pattern: read the settings, then build the scene from them.
2. Choose the canvas from it, and give the result to the scene's `spec`:

   ```blood
   let wide = bloodshot.CanvasSpec.hd1080p60()
   let spec = if shape == "tall" {
       wide.with_size_px(bloodshot.EvenPx(1080u32), bloodshot.EvenPx(1920u32))
   } else { wide }
   ```

3. Choose the layout from it too: positions, line breaks and type sizes for each shape. Words, timing
   and sound stay shared, so a changed line changes every shape.
4. Check each shape. If a `verify` fails, stop and fix it before the next command: the program in
   `target/` can still be the last good build.

   ```sh
   ./scripts/bloodshot verify <film> --set shape=wide
   ./scripts/bloodshot verify <film> --set shape=tall
   ```

5. Make stills of each shape with the same `--set`, in separate folders, and lay the guides over them
   with `safe_areas.py draw --on`. Get them approved.
6. Render each shape to its own file. Keep every other flag the same, and add none that sets a size:

   ```sh
   ./scripts/bloodshot render <film> target/<film>-wide.mp4 --set shape=wide
   ./scripts/bloodshot render <film> target/<film>-tall.mp4 --set shape=tall
   ```

   `--draft`, `--previs` and most presets set a landscape size. With one of those, give the shape's
   `--size` as well.
7. Check each finished file's size, length, picture and sound. One good shape does not prove the other.

## 5. Delivery

1. Name files `campaign_shot-or-cut_ratio_size_version`, for example `tonic_30s_9x16_1080x1920_v03`.
2. Export from the job file so a change to the master re-runs every ratio.
3. Keep the job file, path files and manifest with the project: they are the record of how each
   frame was derived.
