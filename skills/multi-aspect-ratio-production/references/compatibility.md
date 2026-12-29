# Compatibility

| Item | Status | Detail |
|---|---|---|
| Python 3.13.x, Windows 11 | Tested | All scripts and tests |
| Python 3.10 to 3.12 | Documented, not tested | No newer syntax is used |
| Ubuntu | Documented, not tested | The CI workflow runs the suite there; it was not run from this machine |
| macOS | Documented, not tested | No platform-specific code |
| FFmpeg and ffprobe 9.1 | Tested | crop, pad, scale, sendcmd, setparams, overlay, gblur, rotation side data |
| FFmpeg 8 and earlier | Conceptual | Not run; media tests skip below FFmpeg 7. Check colours and tags on your release |
| NumPy 2.5.5, SciPy 1.18.1 | Tested | Path solver |
| opencv-python-headless 5.1.0.95 | Tested | Colour, template, motion and MIL methods, sub-pixel renderer |
| OpenCV 4.x | Documented, not tested | The calls used exist there |
| TrackerNano, TrackerVit | Documented, not tested | Need separate ONNX model files; not used |
| Pillow 13.0.0 | Tested | Guide overlays and previews |
| Blender 5.3.1, Cycles CPU | Tested | All four ratio modes, stills, `--animation`, save-blend, a scene set to video output |
| Blender 4.2 LTS and other 4.x | Documented, not tested | Camera properties are long-standing; `media_type` and layered actions are 5.x and are guarded in the script |
| Remotion 4.0.551, React 19.3.1, Node.js 26.15.1 | Tested | Stills with installed Chrome 159, headless |
| Remotion headless shell download | Documented, not tested | Default behaviour of Remotion |
| Remotion video rendering | Documented, not tested | Only stills were rendered |
| Full-range, odd-sized and late-starting video | Tested | Converted to limited range; odd edge trimmed; picture offset kept |
| HDR, interlaced sources | Tested as refused | Tone map or deinterlace first |
| 10-bit sources | Conceptual | Written as 8-bit |
| MediaPipe or other detector boxes | Documented, not tested | `--boxes` was tested with hand-made keyframes |
| Stacked two-speaker filter | Tested | Filtergraph run on generated footage |

Blender notes: `shift_x` and `shift_y` are multiplied by the fitted pixel dimension when the view
plane is computed (Blender source, `camera.cc`). Verified here by projecting subject vertices with
`world_to_camera_view`: measured margins matched requested ones to four decimals.
