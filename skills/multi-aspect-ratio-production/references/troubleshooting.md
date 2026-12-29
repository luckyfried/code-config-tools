# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `width not divisible by 2` from libx264 | Odd crop or output size with yuv420p | Use even sizes; `reframe.py` rounds them |
| Crop lands a pixel off | `crop` rounds to the chroma grid | Add `exact=1`, or keep positions even |
| Faces stretched | Non-square pixels treated as square | Scale by SAR first: `-vf "scale=trunc(iw*sar/2)*2:ih,setsar=1"` |
| Portrait phone clip planned as landscape | Read stored size, ignored the rotation flag | Use display size; `media.probe` swaps it |
| Colours shift in a tracked output | Raw frames labelled with output `-colorspace` | Label with the `setparams` filter |
| Overlay graphic colour slightly off | RGB still converted with a different matrix from the video | Convert it explicitly with `scale=out_color_matrix=...` |
| `source pixels are not square` | Anamorphic input to the tracker | Conform first |
| `variable frame rate source` | Screen recording or phone footage | `-fps_mode cfr -r 30` |
| `source carries rotation metadata` | Tracker needs baked rotation | Re-encode once with FFmpeg, which rotates by default |
| `interlaced source` | Broadcast or tape footage | Add `-vf bwdif=mode=send_frame` to the conform command |
| `subject box ends at ... outside` | Corner coordinates given as width and height, or a box from another resolution | Give x y w h in square pixels of this source |
| `overlay is WxH` | Title drawn for another ratio | Redraw at the output size |
| `picture moved ... against the sound` | The output does not start where the source picture starts | Re-export with the bundled renderer; do not strip timestamps |
| `HDR source` | PQ or HLG transfer | Tone map deliberately, then reframe |
| `subject lost in N% of a shot` | Method does not suit the shot | Colour: tighten `--hsv`. Motion: only for a subject that keeps moving on a static camera. Else `--boxes` |
| Window follows the wrong thing | Another object matches colour or moved | Draw `--init` and use template, or supply boxes |
| Report clean but subject clipped | Tracker drifted; the check uses the tracked box | Read `*_check.jpg`; change method |
| Window glides across a cut | Cut not detected (similar colours either side) | `--cuts 96 240`; it replaces detection, so list every cut |
| `path has N frames, source M` on export | Path solved on a different file | Re-run the tracker on this source |
| Blender script exits 0 after a traceback | Missing flag | Add `--python-exit-code 1` |
| 9:16 render shows less at the sides than expected | `sensor_fit` AUTO moved the sensor width to the vertical | Choose a ratio mode; see `fundamentals.md` |
| Set edge visible in one ratio | Wider or taller view than the set | Extend the set |
| `the camera's lens is animated` (or shift, sensor, f-number) | Per-ratio override would be overwritten | Compose a camera per ratio and use mode `camera` |
| Remotion downloads a browser on first render | It uses Chrome Headless Shell by default | Allow it, or set `CHROME_PATH` for the example script |
