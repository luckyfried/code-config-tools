# Windows

The official docs call Windows support experimental. `bloodshot frames` does not work there (use `review`), and there
is no published Windows command line download. Commands here are for PowerShell, 5.1 or 7. Linux inside WSL2 is Linux:
use `linux.md`, and the WSL2 notes there and in `graphics-card.md`.

## What to install first

| Needed | Check |
| --- | --- |
| Git for Windows | `git --version` |
| LLVM 19 or later, with `lld-link`, `llvm-ar`, `llvm-dlltool` and compiler-rt | `& "C:\Program Files\LLVM\bin\clang.exe" --version` |
| Visual Studio C++ Build Tools, x64 | the Visual Studio Installer lists them |
| Windows 10 or 11 SDK | `Test-Path "${env:ProgramFiles(x86)}\Windows Kits\10\Include"` |
| `glslc.exe` from the Vulkan SDK, only for films with their own shaders | `glslc --version` |

Get each from its own publisher: Git for Windows, the LLVM project's releases, Microsoft, LunarG. Choose a numbered
release and check it with the published checksum or `Get-AuthenticodeSignature FILE`.

Installing the Build Tools needs administrator rights. Ask first. Download the Build Tools bootstrapper from
Microsoft's page "Use command-line parameters to install Visual Studio", then run:

```powershell
.\vs_buildtools.exe --passive --norestart --add Microsoft.VisualStudio.Component.VC.Tools.x86.x64 --add Microsoft.VisualStudio.Component.Windows11SDK.26100
```

Let the installer window finish. Microsoft's result codes: 0 is success, 3010 is success with a restart needed, 740
means it needs administrator rights. That SDK number is the recommended one for the 2022 edition; for another edition
read its component list. If Visual Studio is already installed, add the two components through its Installer instead.

If LLVM is elsewhere, set `$env:BLOOD_CC` to the full path of its `clang.exe` in every session.

## Checkout

Use a short path, such as a folder directly under a drive. The scripts must keep Unix line endings:

```powershell
cd STUDIO
git clone -c core.autocrlf=input https://github.com/anomalyco/bloodshot.git
```

Then check out the commit as in the main steps. If `bloodshot.cmd` says a script has CRLF line endings, run
`git config core.autocrlf input` in the checkout and check out `scripts/` again.

## Setup

```powershell
cd STUDIO\bloodshot
.\scripts\bloodshot.cmd setup
$LASTEXITCODE
```

It must print `Environment ready` and exit 0. Use this form when PowerShell refuses to run `windows-setup.ps1`; do not
change the computer's script policy.

The official docs say setup never changes global tools, the registry or the user's `PATH`. It stages these inside the
checkout and checks each download's SHA-256: the compiler, its packages, wgpu-native v29.0.1.1, FFmpeg 8.1.3 and zlib.
Its last check prints library versions and `wgpu=ok`. That does not name a card and is not proof of one.

A warning about `glslc.exe` matters only for films with their own shaders.

To keep the compiler's cache in the chosen folder, set `$env:BLOOD_CACHE_DIR` to a native Windows path outside the
checkout, and `$env:BLOODSHOT_ASSET_CACHE` likewise, in every session.

## FFmpeg

Setup brings the right version, from a dated release with a fixed checksum, in the GPL form that includes software H.264
and HEVC. Do not add another. The launcher uses the staged tools by itself, so check the staged copy, not one on the
person's `PATH`:

```powershell
$ff = ".\target\win\bin\ffmpeg.exe"
& $ff -version | Select-Object -First 1
& $ff -hide_banner -filters | Select-String '\bzscale\b'
& $ff -hide_banner -encoders | Select-String '\b(libx264|libx265)\b'
```

Pass: version 8.1.3, a `zscale` line, and both encoders. A build chosen with `-FfmpegLicense lgpl` has neither encoder:
export then needs `--backend nvenc` or `--backend mf`. A build supplied with `-FfmpegRoot` must pass the same checks.

`bloodshot.cmd` loads the staged tools itself. To run them or a built film directly, first load
`. .\target\win\env.ps1` in PowerShell, or `source target/win/env.sh` in Git Bash.

After the first `verify`, the official steps also run `.\scripts\bloodshot.cmd warmup`.

Go back to the main steps: card, picture.

## Outside the chosen folder

- Git, LLVM, Build Tools, Windows SDK, Vulkan SDK. Remove through Settings, Apps, only if the person asks.
- Unless both cache settings were always used: `%LOCALAPPDATA%\bloodshot`, and the compiler's default cache.
