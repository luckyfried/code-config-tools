# Reading the graphics card output

These lines appear on the error output with `BLOODSHOT_GPU_INFO=1`. The variable counts as on for any
value on Linux and Windows, including `0`, so unset it to turn it off.

| What you see | Meaning |
|---|---|
| Linux, Windows: `trace: wgpu 1920x1080, …` | 3D is traced on the adapter the `compute:` line names. That is the graphics card unless the line matches the software row below. |
| Linux, Windows: `trace: CPU (<reason>)`, or without diagnostics `trace: falling back to CPU (<reason>)` | 3D is traced on the processor. Tell the person the reason in the brackets. |
| `compute: …` naming `llvmpipe` or marked `CPU` after `type=` | Only a software graphics driver was found. |
| `compute: …` naming the card, but no `trace: wgpu` line | The card was found. This does not show it traced the frame. |
| Linux, Windows, a 3D shot, no `trace:` line at all | Look for `BLOODSHOT_TRACE=cpu` in the environment. It selects the processor and prints nothing. |
| macOS: `trace: stages …`, `trace: pso …` | 3D is traced with Metal. The `_ms` values show which stage is slow. |
| A 2D shot with no `trace:` line | Normal. These lines describe 3D tracing only. |

Causes of processor tracing on Linux and Windows:

- the scene uses `SphereCloud3D`, an active `Medium3D` or an active `MatExt`: the card's tracer does
  not support them, so installing a driver will not help. Change that element or accept the time;
- no usable driver: fix the driver (`docs/setup.md`). Under WSL2 the card may be hidden unless
  `WGPU_ALLOW_UNDERLYING_NONCOMPLIANT_ADAPTER=1` is set;
- Windows with only the older D3D12 shader compiler: see `BLOODSHOT_WGPU_BACKEND` in `docs/setup.md`.

## Work that stays on the processor

On Linux and Windows some effects and grades run on the processor even when 3D is on the card, and
each finished frame is copied back through main memory. A 2D or effects-heavy shot can therefore be
slow with a healthy card. To find the effect, time the same range with that one effect removed.

Bloodshot's own frame-time goal applies to macOS only, so do not promise that speed on other systems.
Windows support is experimental.

A system monitor that shows the card busy is supporting evidence only. Other programs, and the video
encoder, use the card too.
