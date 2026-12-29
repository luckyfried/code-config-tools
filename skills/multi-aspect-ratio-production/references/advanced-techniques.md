# Advanced techniques

## The path is a camera operator

A window that follows the subject exactly looks like a fault. Operators hold, pan at a steady
speed, and ease. `track_crop.py` reproduces this by solving, per shot and per axis:

    minimise  w1 |Dx| + w2 |D2x| + w3 |D3x| + follow x max(0, |x - target| - deadband)
    subject to  low(t) <= x(t) <= high(t)

where `low` and `high` come from the margin inequality in `fundamentals.md`. Minimising the L1
norm (not the sum of squares) makes many differences exactly zero, so the result is made of
constant, linear and parabolic pieces. This is the formulation of Grundmann, Kwatra and Essa
(2011) for stabilisation, applied here to reframing; they recommend weighting the third
difference about an order of magnitude above the others. The follow term and deadband are this
script's additions. It is a linear programme, solved with SciPy HiGHS.

Tuning:

| Symptom | Change |
|---|---|
| Subject rides the margin edge | Raise `--follow` (2 to 4) |
| Window chases small movements | Raise `--deadband` to 0.1 |
| Lazy, late pans | Lower `--deadband`, raise `--follow` |
| Subject nearly leaves frame | Wider `--margins`; they are hard limits |

Margins for tracking should be larger than the delivery margins (the default is 8%), so detector
error does not put the true subject over the line.

`--smoother gaussian` is kept for comparison: it never comes to rest, and clamping it to the
bounds leaves velocity kinks.

The same three behaviours, chosen per shot, are what Google's AutoFlip describes as stationary,
panning and tracking modes, with padding when required content cannot fit.

## Speed

The report gives peak speed in crop widths per second. As a house threshold, review anything
above 1.0: a fast pan in a narrow frame on a phone is tiring and smears under compression. Fixes
in order: cut instead of pan, widen the ratio's crop with padding, or re-time the edit.

## Several subjects

Ratios narrower than the spread need a choice, not an average. A window placed midway between
two people shows neither. Options: union box if it fits; alternate on dialogue with cuts; stack
(two crops, one above the other, in 9:16); pad.

Stacking example for two speakers in a 1920x1080 master:

```bash
ffmpeg -i two.mp4 -filter_complex "[0:v]split[a][b];[a]crop=960:854:0:113,scale=1080:960[t];[b]crop=960:854:960:113,scale=1080:960[u];[t][u]vstack,setsar=1[v]" -map "[v]" -map 0:a? two_9x16.mp4
```

The crop height 854 is 960 x 960 / 1080, rounded to even.

## Sub-pixel motion

FFmpeg's `crop` moves in whole pixels (two, with subsampled chroma). On slow moves that reads as
judder. The sub-pixel renderer decodes to YUV 4:4:4, shifts each plane by a fraction with cubic
interpolation, resizes and re-encodes; no RGB round trip is involved. It is slower than the
`sendcmd` route. Use `--renderer ffmpeg` for fast pans or long material where steps are invisible.

The `sendcmd` route writes `crop x` and `crop y` commands half a frame before each frame time; it
was verified frame-exact against the source.

## Depth of field across ratios

Changing focal length at a fixed f-number changes aperture diameter, hence blur. Two consistent
choices, per ratio `dof`:

- `keep-aperture`: the physical diameter (lens / f-number) is unchanged. The result matches a
  crop of one photograph.
- `keep-look`: the blur disc keeps its size relative to the frame's short side, so products look
  equally soft behind in every delivery.

Blender accepts f-numbers no real lens has. State that the value is a rendering control.

## Set extension

A 9:16 view of a set built for 16:9 sees above and below it; keep-height plus fit-subject can
see past the sides. Build sweeps that curve upwards and continue past the widest and tallest
framing, or add a gradient world. Do not fill a missing strip with a mirrored or blurred edge in
a product shot.

## Padding that looks intended

In order of preference: extend the real background (clean plate, set, design layer); solid brand
colour with a graphic above and below; blurred, darkened copy of the frame. Never stretch.

## Audio and text

Reframing does not change timing, but re-laid text can: two lines becoming four need longer on
screen. Re-check reading time per ratio.
