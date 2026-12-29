# Fundamentals

## Frame shape

Aspect ratio = width / height in display (square) pixels. Stored pixels may not be square:
display width = stored width x SAR. 1440x1080 with SAR 4:3 displays as 1920x1080.

| Delivery | Size | Megapixels | Share of a 16:9 master's width in a centre crop |
|---|---|---|---|
| 16:9 | 1920x1080 | 2.07 | 100% |
| 4:5 | 1080x1350 | 1.46 | 45.0% |
| 1:1 | 1080x1080 | 1.17 | 56.3% |
| 9:16 | 1080x1920 | 2.07 | 31.6% |

## Crop

Largest crop of target ratio r inside a W x H source:

- if W/H > r: height = H, width = H x r
- else: width = W, height = W / r

Round each side to even. From 1920x1080, 9:16 is 607.5 wide, so 608: an aspect error of 0.08%.

Enlargement = output width / crop width.

| Master | 9:16 crop | Enlargement to 1080x1920 |
|---|---|---|
| 1920x1080 | 608x1080 | 1.78 |
| 2560x1440 | 810x1440 | 1.33 |
| 3840x2160 | 1216x2160 | 0.89 |

To deliver all four 1080-class sizes from a 16:9 master with no enlargement, the master must be
at least 1920 high (9:16 needs it): about 3414x1920, so UHD in practice.

## Keeping a subject inside margins

Window of width w, subject from s0 to s1, margins m0 and m1 as fractions of the window. The
window origin x satisfies both margins when

    s1 - (1 - m1) w  <=  x  <=  s0 - m0 w

intersected with 0 <= x <= W - w. An empty first range means the subject is wider than
(1 - m0 - m1) w: no position works. An empty intersection means the subject is too near the
source edge: only padding restores the margin. Centre the subject in the safe span, not in the
frame, when the margins are unequal:

    x = (s0 + s1) / 2 - (m0 + 1 - m1) / 2 x w

## Pad and fit

Fit inside a canvas: scale = min(Cw / W, Ch / H). Fill a canvas: scale = max(Cw / W, Ch / H).
A 16:9 picture fitted into 1080x1920 is 1080x608: it covers 31.7% of the frame. In FFmpeg,
`force_original_aspect_ratio=decrease` fits and `increase` fills; add `force_divisible_by=2`.

## Open matte and protected centre

Open matte: render or shoot a canvas of width = the widest deliverable and height = the tallest,
then every ratio is a pure centre crop. For the four sizes above that is 1920x1920, 3.69
megapixels, against 6.76 for four separate renders, but composition is compromised: nothing
outside the centre is safe.

Protected centre: the area visible in every crop. For 16:9, 9:16, 1:1 and 4:5 from 1920x1080 it
is the central 608x1080. Put priority 1 elements there and the set can be cropped without
tracking. Apply margins inside each crop, not to the master.

## Safe areas

| Standard | Action | Graphics or title | 1920x1080 pixels |
|---|---|---|---|
| EBU R 95 | 3.5% each side | 5% each side | 1786x1004 and 1728x972 |
| SMPTE ST 2046-1 | 93% of width and height | 90% | 1786x1004 and 1728x972 |

Both are written for 16:9 television. For other ratios and for social placements they are a
starting point: vertical players cover parts of the frame with captions, buttons and account
names, mostly at the bottom. The `social-feed-house` and `vertical-social-house` profiles in
`templates/safe-areas.json` are planning defaults of this skill, not platform specifications.

## Field of view in Blender

Horizontal field of view = 2 atan(sensor / (2 x lens)) along the fitted side. With `sensor_fit`
AUTO, `sensor_width` is applied to the longer image side.

| 50 mm lens, 36 mm sensor, 1080x1920 | Horizontal | Vertical | Lens with horizontal fit |
|---|---|---|---|
| Unchanged camera (AUTO) | 22.9 | 39.6 | 88.9 mm |
| keep-height (same vertical view as 16:9) | 13.0 | 22.9 | 158.0 mm |

Lens shift is a fraction of the fitted side; positive `shift_x` moves the view right (the subject
moves left in frame). Shift and focal length together select any rectangle of the image plane
without moving the camera.
