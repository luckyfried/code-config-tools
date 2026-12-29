---
name: film-render-check
description: "Times a short range of each shot before a full Bloodshot render, tells the person how long the whole film will take, finds and fixes the slow shots, and checks the finished file's picture and sound. Use before any long or final Bloodshot render, when a render is slow or was interrupted, and before saying a rendered film is done."
---

# Film render check

Use this with the official Bloodshot skill, which teaches filming, flags and tools. This skill adds
three things: a time for the whole film before anyone waits for it, a rule for stopping a slow
render, and a check of the finished file.

Written against Bloodshot commit `e2038dc` (Blood 0.0.23). Read the checkout first: run
`./scripts/bloodshot render --help`, `./scripts/bloodshot render <film> --help` and
`./scripts/bloodshot probe --json --section env`. Where they or `skills/bloodshot/references/`
disagree with this page, follow them.

Run commands from the Bloodshot checkout, in a shell with `time` (bash or zsh; Git Bash on Windows).
On Windows run `source target/win/env.sh` first, so that direct film, `ffmpeg` and `ffprobe` commands
use the checkout's own tools. `<film>` is the film's name. Checks 6.1 to 6.5 need `ffprobe` and
`ffmpeg`.

## Before you start: write down what was asked

Record these from the person's brief, asking only for what is missing:

- width, height, frame rate, length in seconds, file type;
- sound: a soundtrack, or deliberately silent;
- whether the film is meant to open or close on black;
- the longest wait the person accepts.

Settle one line of **delivery flags** (preset or size, scale, rate, shutter, backend, `--resume` or
not) and use that same line for every sample and for the full render. A preset can change the size,
so read the size and rate printed on the `render: starting` line
(`render: resuming` with `--resume`) and compare them with the request.

Convert the length to frames: `frames = seconds × rate`. Bloodshot rounds a fraction up, so agree the
whole number of frames now. Frame ranges are end exclusive. Write frames as `f90`; a bare `90` means
90 milliseconds.

A film in more than one shape is checked once per shape. Each shape has its own delivery flags, with
its `--set` value in them, its own timing sheet and its own output name.

## 1. Sample every shot

1. List the shots with start and end frames, from `Scene.cuts` and the film's source. Together they
   must cover every frame once. When a shot changes a lot inside (the camera closes in, smoke or
   glass appears), split it and list the parts as separate shots. Where shots overlap in a
   transition, give those frames to one row only. Join a one-frame cut to a neighboring shot's row.
2. In each shot choose a range at its heaviest moment: most of the picture filled, most lights,
   glass, fog, blur or particles. Never sample only the opening. Two shots may share one sample only
   when they have the same set, lighting, effects and framing; say so on the sheet.
3. Run `mkdir -p target/check`, then one throwaway frame. It builds the film and fills the caches, so do not record it.
4. For each shot time two renders, one frame and then the range, both starting at the same frame.
   Add 1 to the start frame for the first, and the range length for the second. `EXT` is the
   delivery file's full suffix, such as `mp4`, `hevc.mp4`, `10bit.mp4` or `mov`, because it can select
   the encoder:

```sh
time ./scripts/bloodshot render <film> target/check/shot-one.EXT --from f240 --to f241 <delivery flags>
time ./scripts/bloodshot render <film> target/check/shot-range.EXT --from f240 --to f264 <delivery flags>
```

5. Record the `real` time of both, and the range's `dedup` count from its final `rendered:` line.
   Choose a range long enough that the second command takes at least 5 seconds more than the first.
   If one frame alone takes minutes, two frames are enough.

Rules for a valid sample:

- **Delivery settings only.** `--draft` renders 960×540 at 30 fps, 1x scale, one shutter sample, no
  shutter angle and no sound. `--previs` is the same at 12 fps and also skips verification. Use
  either to judge pacing, never as the timing for the projection. If only a draft time exists, say
  "this is a draft, which is smaller and cheaper; I have not timed the real settings yet".
- **`dedup` should be 0.** Repeated still frames cost almost nothing and make a shot look fast. Move
  the range to where the picture changes. If the whole shot is still, keep the count on the sheet.
- **Do not take the time from the `rendered:` line.** Its fps counts repeated and resumed frames as
  rendered, and its milliseconds leave out loading and verification.
- **Same machine, nothing else heavy running, and `BLOODSHOT_GPU_INFO` unset.** Diagnostics can slow
  the work. The variable counts as on for any value, including `0`.
- **Include `--resume` if the full render will use it.** It saves every frame as a PNG, which adds
  time.

## 2. Project per shot and tell the person

Fill in the [timing sheet](references/timing-sheet.md). The arithmetic is:

- time per frame = (range time − one-frame time) ÷ (range frames − 1)
- startup = one-frame time − time per frame; use the largest across the shots
- projected total = startup + the sum over shots of (shot frames × that shot's time per frame)

[scripts/project_render.py](scripts/project_render.py) does this from a CSV and refuses a sheet with
gaps, overlaps or a sample too short to use. Give it this skill's real path. It needs Python 3 and
writes nothing:

```sh
python3 path/to/film-render-check/scripts/project_render.py target/check/sheet.csv --frames 900
```

Add `--runs N` when the film is split into N commands, because each one pays startup again.

Before starting the full render, tell the person: the projected total, the clock time it should
finish, the slowest shot with its share of the total, and that it is an estimate from samples. Give
the per-shot list, not one average. If the projection is longer than they accept, do not start: go to
step 3. If they gave no limit and the projection is over 10 minutes, ask before starting.

## 3. When it is slow, find out why first

**No graphics card?** Read the graphics card line in the setup report (`setup-report.txt`, beside the
checkout). If it says "On the processor, no card", there is nothing to check and nothing to ask: go to
step 4.

**Otherwise check the card first.** Render one frame of the slow shot with diagnostics on and read
the error output:

```sh
BLOODSHOT_GPU_INFO=1 ./scripts/bloodshot render <film> target/check/gpu.EXT --from f240 --to f241 <delivery flags>
```

- Linux, Windows: `trace: wgpu …` together with a `compute:` line that names the card, not marked
  `CPU`, means the card traced the 3D. `trace: CPU (<reason>)` or
  `trace: falling back to CPU (<reason>)` means the processor did: tell the person the reason.
- macOS: `trace: stages …` means Metal traced it, and its `_ms` values show the slow stage.
- A `compute:` line alone shows only that the card was found.
- A 3D shot with no `trace:` line: look for `BLOODSHOT_TRACE=cpu`, which selects the processor
  without saying so. A 2D shot normally has no such line.

[Reading the graphics card output](references/graphics-card.md) has every line, the causes and what
fixes each one. Some scene elements always use the processor on Linux and Windows, and no driver
changes that.

`BLOODSHOT_TRACE=wgpu` turns a silent fallback into an error, which is useful for a long render that
must use the card. It also accepts a software adapter, so read the `compute:` line too. A hardware
encoder (`--backend vaapi`, `nvenc`) speeds up encoding only. It does not mean the picture is drawn on
the card.

## 4. Fix one cause at a time

1. Pick the shot with the largest share of the total. Halving a shot that takes 5% saves almost
   nothing.
2. Keep a still from the shot at delivery settings:
   `./target/<film> --stills target/check/before --at f240,f252 <delivery flags without the backend or --resume>`
3. Change **one** thing, in that shot only:

| Likely cause | One change to try |
|---|---|
| Many outer motion-blur samples on a slow 3D shot | `--shutter-range 240..360:4` lowers them for those frames only |
| Many path samples or bounces | lower them in that shot's `Trace3D` settings. `BLOODSHOT_SPP` and `BLOODSHOT_BOUNCES` are good for a trial but change the whole film |
| An effect that forces the processor | replace or remove that effect in that shot |
| Startup is the largest share | a texture, mesh or score is built on every launch: cache it. Fewer frames or samples will not help |
| Every shot is slow and the card is in use | size, scale and frame rate are the cost. Changing them changes what is delivered, so ask |

4. Time the same frames again with the same two commands. Make the same stills into
   `target/check/after`, then look at both pictures at full size and run
   `./scripts/bloodshot image diff target/check/before/f240.png target/check/after/f240.png --json`.
5. Show the person both stills and one sentence: old and new time per frame, new projected total,
   and what looks different. If the change saved little or looks worse, undo it before trying the
   next. Motion blur and flicker do not show in a still, so also watch the range.
6. Update the sheet and project again.

Do not lower quality across the film to fix one shot. Do not make two changes between timings.

## 5. Run it so that work is kept

**Check the sound before the picture.** The full mix can be written without drawing a frame, so a
sound fault is found before the long wait. Skip this for a film approved as silent: it has no sound to
write, and the first command would stop with an error.

```sh
./target/<film> --audio-out target/check/mix.wav
./scripts/bloodshot qa --audio target/check/mix.wav --json
```

Add the film's `--set` values to the first command. If `passed` is `false`, find the failed entry as
6.3 describes, fix the sound, build again with `./scripts/bloodshot verify <film>`, and repeat both
commands. If `verify` fails, stop and fix that first: the program in `target/` can still be the last
good build, with the old sound. Start the full render only when it passes, or when the person has accepted the reason.

A plain render that is stopped leaves nothing to continue from, so choose before you start. For any
render over about 10 minutes use one of these:

- **`--resume`, from the first run.** Finished frames are kept in `<output>.resume/`. After a stop,
  run the identical command again. The line `render: resuming … N/M staged` shows what was kept.
  It needs disk space for one PNG per frame until the end. It is refused for a film with a 16-bit
  canvas and, on macOS, for 10-bit HEVC, AV1 and `.rgb16.mov` output.
- **`--chunk k/N`** with `--no-audio`, for k from 1 to N, one file each. Works for every format. A
  stopped chunk is lost, finished chunks are kept. Combine with `--resume` where that is allowed.
  Joining is described in [chunks and small changes](references/chunks-and-changes.md).

**Danger:** `--resume` compares settings, `--set` values and rendering variables, but not the film's
source. After editing the film it will mix old frames with new ones without a warning. After any
source or asset edit, use a new output name, or delete that output's `.resume` folder.

If `--resume` refuses because settings do not match, read which one differs and restore it. Delete
the folder only when the change was intended.

**While it runs.** Progress lines look like `render: frame 120/900 (13%, ~2.1 fps, 57000 ms)`. That
fps is an average since the start, and after a resume it counts the kept frames, so it is not the
present speed. Compare with the sheet instead:

```sh
python3 path/to/film-render-check/scripts/project_render.py target/check/sheet.csv --frames 900 --at-frame 120 --elapsed 75
```

`--elapsed` is wall seconds since the command started. For a chunk, add
`--from-frame` with the first frame this command had to render. After a resume, kept frames are encoded
again before new ones are reported: do not compare the first progress line, but use its frame and elapsed
seconds as `--from-frame` and `--from-elapsed` for the next check. A chunk's progress lines count from
zero, so add the chunk's first frame to get `--at-frame`. If the kept frames of a resumed run have
gaps, the count is not a position in the film: skip this comparison. From the second check on, give the
last check's numbers as `--from-frame` and `--from-elapsed`, so that many fast frames do not hide a
slow shot that has just begun.

- Report at the first check, at each new shot, and at least every 10 minutes: frames done, shot,
  projected finish, and whether it is early or late.
- **Stop** when two checks in a row, at least a minute apart, show 2x the projected time or more. Stop
  that process only, with Ctrl-C or its process number. Then say which shot, how far from the
  projection, and what step 3 shows. Do not leave it running while you investigate. A quiet log is
  not a reason to stop: verification and the encoding of kept frames print no progress.
- As a safety limit add `--timeout SECONDS` at about twice the projection. It stops the render with
  exit code 124. Use it with `--resume`, or the work is lost.

When it finishes, state the actual time beside the projection: "projected 42 min, took 51 min; shot
4 was slower than its sample". Give this even when the estimate was poor.

## 6. Check the finished file

A `rendered:` line means a file was written. It does not mean the film is right. Check the final
delivered file itself, after any joining. `OUT` is that file.

**6.1 Shape and length.**

```sh
ffprobe -v error -count_frames -show_entries stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames,duration,sample_rate,channels -of json OUT
```

Width, height and rate must equal the request exactly (`60/1` is 60; `30000/1001` is not 30).
`nb_read_frames` must equal the agreed whole number of frames. One frame short is a failure to explain.

**6.2 Sound track.** For a film with sound there is one audio stream, and its duration is within
0.05 seconds of the picture's. For a silent film there is none. A track can be present and silent, so
6.3 is still needed. Some formats give no stream duration: use the length of the extracted WAV.

**6.3 Loudness.** Skip this for a film approved as silent. Measure the sound inside the finished file, not the mix it came from:

```sh
ffmpeg -v error -nostdin -y -i OUT -map 0:a:0 -c:a pcm_s16le target/check/final.wav
./scripts/bloodshot qa --audio target/check/final.wav --json
```

Take pass or fail from the command's `passed` field, which also covers other defects such as clicks. The
`checks` list names each test: `true` passed, `false` failed. Tell the person which one failed, in plain
words. Two names need explaining:

- `sof_chop` is `false` when the sound is already loud in its first 20 ms, so it seems to start
  mid-sound. Start it slightly later or give it a short fade in.
- `eof_chop` is `false` when it is still loud in its last 20 ms, so it seems cut off. Let it die away,
  or fade it out before the film ends.

Where a hard start or end is wanted, add `--allow-sof-cut` or `--allow-eof-cut` and say so. For a film
that loops, use `--loop`, which tests the join instead.

The loudness and clipping limits are −24 to −12 LUFS integrated, true peak at or below −1 dBTP, and zero
clipped samples, as in the official `references/qa.md`. Without that tool, read `I:` and the true `Peak:`
from the summary of `ffmpeg -nostats -i OUT -filter_complex ebur128=peak=true -f null -`, and say
that clipping was not counted. A sparse film of effects can be quieter by design: report the number
and ask, and do not push it up to pass.

**6.4 First and last frames.** Save both and open them:

```sh
ffmpeg -v error -nostdin -y -i OUT -frames:v 1 target/check/first.png
ffmpeg -v error -nostdin -y -sseof -1 -i OUT -update 1 target/check/last.png
ffmpeg -nostats -nostdin -i OUT -vf blackdetect=d=0.03:pic_th=0.98 -an -f null -
```

Neither may be one flat color, black or otherwise, unless the person asked for that. Every
`black_start` line must match a black moment in the plan. That scan can miss a single black frame at
the very end, so the pictures decide. For a film shorter than a second, leave out `-sseof -1`.

**6.5 The whole film.** Make a sheet of 12 frames spread over the film, with `12/SECONDS` as the
rate, and open it. Then open one full-size frame from the middle of every shot, using `-ss` before
`-i`:

```sh
ffmpeg -v error -nostdin -y -i OUT -vf "fps=12/SECONDS,scale=480:-2,tile=4x3" -frames:v 1 target/check/sheet.png
ffmpeg -v error -nostdin -y -ss 5.5 -i OUT -frames:v 1 target/check/shot-2.png
```

Those sizes suit a wide film. For a vertical one use `scale=270:-2,tile=6x2`, so the sheet fits a screen.

Look for missing objects or text, wrong order, a shot from an older version, noise, and black or
repeated frames. After joining, also open the frames on both sides of each join.

**6.6 Scan.** Run `./scripts/bloodshot qa --video OUT --strict-health --json`. It reports flashes and
frozen or black spans. Add `--hold FROM..TO`, in seconds, for each planned still hold. A dark or very slow
shot can be reported as frozen although it moves. Open two full-size frames from the reported span,
well apart. If they differ as the plan says, add `--hold` for that span only, scan again, and say in
the report that you did. If they are the same where movement was planned, the shot is at fault. Never
put a hold over the whole film. A black span it
reports is a failure only if the approved opening or ending does not call for it. Its black-opening
check allows short black heads, so it does not replace 6.4.

If any check fails, do not call the film done. Say which check, the value found and the value
expected. Fix it, then run every check that applies on the new file.

## After a small change

Re-render only what changed, then run all of step 6 on the new file:

- sound only: export the new mix and join it to the existing picture; no frame is rendered again;
- one shot: re-render only the chunks that hold changed frames, if the film was kept as chunks;
- something shared by several shots, or a new length: every shot it touches must be rendered again.

[Chunks and small changes](references/chunks-and-changes.md) has the steps and limits.

## Report honestly

State what you measured, what you projected, and what you only assumed. Name each check you could not
do on this machine, such as not hearing the sound: a loudness number does not show that the music is
right. If you looked at 12 frames, say 12 frames, not "the whole film".
