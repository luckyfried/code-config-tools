# macOS

Needs macOS 15 or later on Apple Silicon. There is no processor fallback for 3D on macOS: a 3D film either draws with
Metal or stops with an error.

## Command Line Tools

`xcode-select -p` prints a path when they, or Xcode, are installed. Xcode already contains them.

To install, ask the person, then run `xcode-select --install`. A system window opens: the person presses Install and
accepts the licence. You cannot do this part for them, and it may ask for an administrator password. They include git.

Bloodshot asks for the latest version, because the compiler must accept C23 `#embed`. Test it:

```sh
printf 'const unsigned char b[] = {\n#embed "/etc/hosts"\n};\n' | clang -std=c23 -x c -fsyntax-only -
```

No output and exit 0 is a pass. If it fails, update the tools in System Settings, Software Update, or see
`softwareupdate --list`. Apple says to look for an update after every macOS upgrade, because the installed version may
not suit the new system. Only one version can be installed at a time;
`pkgutil --pkg-info=com.apple.pkg.CLTools_Executables` prints which.

If `xcode-select -p` points at an old Xcode, tell the person. Switching it affects all their development work, so it is
their decision.

## Settings file

By default setup puts its noise remover (Open Image Denoise 2.5.1) in `~/.local/opt`, and films cache in
`~/.cache/bloodshot`. To keep everything in the chosen folder, write `STUDIO/bloodshot-env.sh` with the real path:

```sh
STUDIO="/absolute/path"
export BLOODSHOT_OIDN_PREFIX="$STUDIO/opt"
export BLOODSHOT_OIDN_LIB="$STUDIO/opt/oidn/lib/libOpenImageDenoise.dylib"
export BLOOD_CACHE_DIR="$STUDIO/blood-cache"
export BLOODSHOT_ASSET_CACHE="$STUDIO/asset-cache"
export BLOODSHOT_METAL_CACHE="$STUDIO/metal-cache"
```

Both denoiser lines are needed: the first says where setup installs it, the second where a film finds it. Create the
compiler's cache with `mkdir -m 700 STUDIO/blood-cache`: it must be private and outside the checkout. Load the file with
`. STUDIO/bloodshot-env.sh` in every new shell before any Bloodshot command, and tell the person. Do not edit their
shell startup files.

## Setup

```sh
cd STUDIO/bloodshot
. ../bloodshot-env.sh
./scripts/bloodshot setup
ls "$BLOODSHOT_OIDN_LIB"
```

Pass: exit 0, `Blood 0.0.23-<9 characters> ready (macos-arm64).`, `OIDN 2.5.1 ready (macos-arm64, Metal).`, and the
file listed.

## FFmpeg

The official macOS steps do not ask for FFmpeg. Do not install it for setup, and write "not needed" in the report.
Some project commands do call `ffmpeg` and `ffprobe`, for example to read imported media or measure loudness. When the
person needs those, check the copy they have:

```sh
ffmpeg -version | head -1
ffmpeg -hide_banner -filters | grep -w zscale
ffmpeg -hide_banner -encoders | grep -w libx264
```

Aim for 8.0 or later with both lines present, the same as on Linux; the docs state no separate macOS version.

Bloodshot pins no FFmpeg build for macOS, and FFmpeg itself publishes only source. Homebrew checks each download against
a recorded checksum, but installs its current version, not one you choose. `brew info ffmpeg-full` shows it. That formula
includes the library behind `zscale`; the plain `ffmpeg` formula does not. Follow what `brew info` says about using it
from `PATH`. Tell the person this copy is not pinned, and record the version.

Go back to the main steps: card, picture.

## Outside the chosen folder

- The Command Line Tools, in `/Library/Developer/CommandLineTools`. Leave them unless asked.
- If a command was ever run without the settings file: `~/.local/opt/oidn-2.5.1`, the link `~/.local/opt/oidn`,
  `~/.cache/bloodshot`, and the compiler's default cache.
- Homebrew packages, if any were added.
