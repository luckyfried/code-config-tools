# Quality control

## Files, automatic

Checked by `export_ratios.py` against the source:

- [ ] Width and height as planned, SAR 1:1, yuv420p
- [ ] Frame rate equal, frame count equal
- [ ] One audio stream if the source has audio
- [ ] Picture start against sound within half a frame of the source
- [ ] Full-range sources delivered as limited range and tagged so
- [ ] Colour space, transfer and primaries unchanged where the source is tagged

Audio is re-encoded to AAC at 192 kbit/s and only the first track is kept. Loudness is not
measured here.

## Framing, per ratio

- [ ] Priority 1 elements inside action margins in every frame (report: 0 violation frames)
- [ ] Check sheet inspected: green box on the subject in all twelve tiles
- [ ] No heads, hands or product edges cut by the frame
- [ ] Headroom consistent between consecutive shots of the same subject
- [ ] Eyelines and screen direction still make sense after reframing
- [ ] No window movement that the shot does not need
- [ ] Peak speed at or below 1.0 widths per second, or reviewed
- [ ] Cuts clean: no one-frame slide at a shot boundary (step through each cut)

## Type and graphics, per ratio

- [ ] All text and logos inside the graphics rectangle (`safe_areas.py check`)
- [ ] Line breaks re-set for the ratio, no single-word last line in a headline
- [ ] Smallest text readable on a phone held at arm's length
- [ ] Logo clear space and minimum size kept
- [ ] Nothing important under the current interface overlays of the placement

## Picture

- [ ] Enlargement at or below 1.25, or accepted
- [ ] No double padding (bars inside bars)
- [ ] 3D: no set edges, no lights in view, depth of field matches between ratios

## Sign-off record

| Ratio | File | Reviewer | Date | Device watched on | Notes |
|---|---|---|---|---|---|
