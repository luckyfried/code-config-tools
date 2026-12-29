# Advanced: one 3D product shot, four composed ratios, one responsive layout

The way a product spot should be made when the source is still a scene file: do not crop it.

1. `remotion/src/layout.mjs` decides where the headline and button go in each ratio.
2. The space it leaves free becomes the subject margins for the Blender camera.
3. Blender renders each ratio from the same camera position, changing only lens, lens shift and
   f-number, so perspective is identical and nothing is cropped or enlarged.
4. Remotion lays the copy over each plate with one component.

The brand and product are fictional. Status: Tested with Blender 5.3.1 (Cycles, CPU), Node.js
26.15.1, Remotion 4.0.551 and an installed Chrome 159 in headless mode, on Windows 11. Rendering
with Remotion's own downloaded headless shell was not tested.

## Run it

From the repository root:

```bash
blender -b -t 4 --python-exit-code 1 --python examples/advanced/build_scene.py -- --out out/advanced/shot.blend
cd examples/advanced/remotion
npm install
node ratios-from-layout.mjs
cd ../../..
blender -b -t 4 --python-exit-code 1 --python scripts/blender_ratio_render.py -- --blend out/advanced/shot.blend --config examples/advanced/remotion/blender-ratios.json --out-dir out/advanced/plates --render --percentage 50 --samples 64
ffmpeg -y -i out/advanced/plates/16x9_0001.png examples/advanced/remotion/public/plate_16x9.jpg
ffmpeg -y -i out/advanced/plates/9x16_0001.png examples/advanced/remotion/public/plate_9x16.jpg
ffmpeg -y -i out/advanced/plates/1x1_0001.png examples/advanced/remotion/public/plate_1x1.jpg
ffmpeg -y -i out/advanced/plates/4x5_0001.png examples/advanced/remotion/public/plate_4x5.jpg
cd examples/advanced/remotion
node render.mjs --guides
```

Set `CHROME_PATH` to an installed Chrome to skip Remotion's browser download. The committed plates
in `remotion/public/` let you run the last step without Blender.

Remotion is free for individuals and companies of up to three people; larger companies need a
company licence. See https://www.remotion.dev/docs/license/pricing.

## Expected result

`plates/ratios-report.json` shows `within_margins: true` for all four ratios, and
`remotion/out/card-*.png` holds four stills at half size with the graphics-safe rectangle drawn.

## What to look at

- The bottle and carton have the same shape in every ratio. Only framing differs.
- `16x9` is not centred: the copy owns the left column, so lens shift moves the product right.
- The button and headline never cross the product because both come from one layout function; a
  test fails if `blender-ratios.json` falls out of step with it.

`templates/blender-ratios.json` is a hand-set variant for the same scene without a layout step.
