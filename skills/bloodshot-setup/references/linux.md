# Linux

Contents: packages by distribution, compiler, FFmpeg, wgpu-native, settings file, setup, what lies outside the folder.

The official docs say Linux is tested on Arch with AMD's Mesa driver and Mesa's software driver. Bloodshot's own
automatic checks run on Ubuntu 24.04. Debian and Fedora are not named as tested: tell the person so.

The commands and downloads here are for x86_64 only. Read the distribution first: `cat /etc/os-release`.

## Packages

Installing needs administrator rights. Show the command and ask. Tell the person first that the install may also upgrade
packages the computer already has. These versions were in each distribution's index in
December 2026; read the current ones with the query command.

| | FFmpeg offered | Clang offered | Query |
| --- | --- | --- | --- |
| Debian 12 | 5.1, too old | 14, too old; add `clang-19` | `apt-cache policy libavcodec-dev clang` |
| Debian 13 | 7.1, too old | 19 | same |
| Ubuntu 24.04 | 6.1, too old | 18, too old; add `clang-20` | same |
| Ubuntu 26.04 | 8.0 | 21 | same |
| Fedora 44 | 8.1 (`ffmpeg-free`) | 22 | `dnf info ffmpeg-free clang` |
| Fedora 45 | 9.0 (`ffmpeg-free`) | read it | same |
| Arch | 9.1 | 23 | `pacman -Si ffmpeg clang` |

**Debian and Ubuntu**

```sh
sudo apt-get update
sudo apt-get install git curl unzip rsync xz-utils util-linux pciutils pkg-config clang glslc zlib1g-dev \
  libfribidi-dev libfreetype-dev libharfbuzz-dev libfontconfig-dev libpng-dev libcairo2-dev libexif-dev \
  libglu1-mesa-dev libicu-dev libwayland-dev libxcb1-dev libxkbcommon-dev libvulkan1 mesa-vulkan-drivers \
  vulkan-tools fonts-noto-core fonts-dejavu-core fonts-liberation
```

Where the FFmpeg offered is 8.0 or later, also add
`ffmpeg libavcodec-dev libavformat-dev libavutil-dev libswscale-dev`. Where it is older, do not add those: use the
pinned build below.

**Fedora**

```sh
sudo dnf install git curl unzip rsync xz util-linux pciutils pkgconf-pkg-config clang glslc \
  zlib-ng-compat-devel fribidi-devel freetype-devel harfbuzz-devel fontconfig-devel libpng-devel cairo-devel \
  libexif-devel mesa-libGLU-devel libicu-devel wayland-devel libxcb-devel libxkbcommon-devel vulkan-loader \
  mesa-vulkan-drivers vulkan-tools ffmpeg-free ffmpeg-free-devel \
  google-noto-sans-fonts dejavu-sans-fonts liberation-sans-fonts
```

**Arch.** This updates the whole system, because Arch does not support partial upgrades. Say so when asking.

```sh
sudo pacman -Syu --needed git curl unzip rsync xz util-linux pciutils pkgconf clang shaderc zlib fribidi \
  freetype2 harfbuzz fontconfig libpng cairo libexif glu icu wayland libxcb libxkbcommon vulkan-icd-loader \
  vulkan-tools ffmpeg noto-fonts ttf-dejavu ttf-liberation
```

`shaderc` provides `glslc`. Add the driver for the card: `vulkan-radeon` (AMD), `vulkan-intel` (Intel), or
`nvidia-utils` with its matching kernel module (NVIDIA).

On the others, `mesa-vulkan-drivers` covers AMD and Intel. NVIDIA's own driver comes by the distribution's documented
route; do not run a downloaded installer over a packaged driver. Under WSL2, never install an NVIDIA driver inside
Linux: the driver belongs to Windows.

## Compiler

Clang must accept C23 `#embed`, which arrived in Clang 19. Test the one that will be used:

```sh
printf 'const unsigned char b[] = {\n#embed "/etc/os-release"\n};\n' | "${BLOOD_CC:-clang}" -std=c23 -x c -fsyntax-only -
```

No output and exit 0 is a pass. If the default `clang` fails and a versioned one passes, set `BLOOD_CC` to the
versioned one in the settings file below. `command -v glslc flock pkg-config` must print three paths.

## FFmpeg

Check the program and the headers separately:

```sh
ffmpeg -version | head -1
ffmpeg -hide_banner -filters | grep -w zscale
ffmpeg -hide_banner -encoders | grep -wE 'libx264|libx265'
printf '#include <libavcodec/version.h>\nLIBAVCODEC_VERSION_MAJOR\n' | "${BLOOD_CC:-clang}" -I/usr/local/include -E -P -x c - | tail -1
```

Pass: version 8.0 or later, a `zscale` line, both encoders, and `62` or higher. Setup accepts any version, so these
four are the only guard.

**Program and headers too old.** Use the build that Bloodshot's own automatic checks pin. It is a dated release with a
fixed checksum:

```sh
cd STUDIO &&
curl -fLO https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45/ffmpeg-n8.1.3-1018-g945159fc5b-linux64-gpl-shared-8.1.tar.xz &&
echo "e74164b65c9ea1487ace76af2c1ff7b3b1476bd4d62bd584b0fd986e0a8f3222  ffmpeg-n8.1.3-1018-g945159fc5b-linux64-gpl-shared-8.1.tar.xz" | sha256sum -c - &&
mkdir ffmpeg &&
tar -xJf ffmpeg-n8.1.3-1018-g945159fc5b-linux64-gpl-shared-8.1.tar.xz -C ffmpeg --strip-components=1
```

If any step fails, stop and report it. Never unpack an archive that did not print `OK`, and never use a "latest" link
instead. This is a GPL build, which matters if the person passes it on to others.

The build looks for FFmpeg in the system folders and `/usr/local`, so the official checks copy it there. This needs
administrator rights. First list the files to be copied, and see whether `/usr/local` already holds any of them:

```sh
(cd STUDIO/ffmpeg && find include lib/lib*.so* ! -type d) > STUDIO/usr-local-ffmpeg.txt
(cd /usr/local && xargs ls -d < STUDIO/usr-local-ffmpeg.txt)
```

"No such file" for every name is the good answer. If any file is listed, do not copy over it: tell the person what is
there and stop. Otherwise:

```sh
sudo cp -dR STUDIO/ffmpeg/include/. /usr/local/include/
sudo cp -dR STUDIO/ffmpeg/lib/lib*.so* /usr/local/lib/
sudo ldconfig
```

The distribution's programs keep using their own older FFmpeg, because the
library names carry a different major number. Where the distribution already offers version 8 the names are the same and
its programs could load this copy, so do not do this there.

**Headers right, program lacks `libx264`.** Expect this on Fedora: its `ffmpeg-free` does not list the x264 or x265
libraries. Download, check and unpack the same build into `STUDIO/ffmpeg`, skip the `sudo` commands, and let the
settings file put its `ffmpeg` first.

**Version 9.** It meets the stated "8.0 or later". If the build stops with an error in FFmpeg code, ask the person about
the `/usr/local` steps above, which put the version 8.1.3 headers first, and report what happened.

Run all four checks again with the settings file loaded.

The `bloodshot frames` tool alone also needs FFmpeg's `libavfilter` headers and ImageMagick's development package
(Debian's `libmagickwand-6.q16-dev`). Setup does not check them, and films do not need them.

## wgpu-native

Bloodshot needs exactly v29.0.1.1:

```sh
cd STUDIO &&
curl -fLO https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-linux-x86_64-release.zip &&
echo "95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a  wgpu-linux-x86_64-release.zip" | sha256sum -c - &&
unzip -q wgpu-linux-x86_64-release.zip -d wgpu-29 &&
ls wgpu-29/include/webgpu/webgpu.h wgpu-29/lib/libwgpu_native.a
```

If any step fails, stop and report it. Both files must be listed. The default place is `~/.local/opt/wgpu-29`; `WGPU_HOME`
below keeps it in the chosen folder.

## Settings file

Bloodshot needs these on every run, not only during setup. Write `STUDIO/bloodshot-env.sh` with the real path:

```sh
STUDIO="/absolute/path"
export WGPU_HOME="$STUDIO/wgpu-29"
export BLOOD_CACHE_DIR="$STUDIO/blood-cache"
export BLOODSHOT_ASSET_CACHE="$STUDIO/asset-cache"
# Only where the default clang is older than 19:
# export BLOOD_CC=clang-20   # clang-19 on Debian 12
# Only with the pinned FFmpeg build:
# export PATH="$STUDIO/ffmpeg/bin:$PATH"
# export LD_LIBRARY_PATH="$STUDIO/ffmpeg/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
```

Create the compiler's cache with `mkdir -m 700 STUDIO/blood-cache`: it must be private and outside the checkout. Load
the file with `. STUDIO/bloodshot-env.sh` in every new shell before any Bloodshot command, and tell the person. Do not
edit their shell startup files.

## Setup

```sh
cd STUDIO/bloodshot
. ../bloodshot-env.sh
./scripts/bloodshot setup
```

Pass: exit 0, a line `Blood 0.0.23-<9 characters> ready (linux-x86_64).`, and `Linux build dependencies ready.`
`NOT ready` lists each missing piece by library name. Match it to this distribution's package list, install, and run
setup again.

Go back to the main steps: FFmpeg check, card, picture.

## Outside the chosen folder

- Distribution packages.
- FFmpeg in `/usr/local`, if copied. With the person's yes, remove only the files named in
  `STUDIO/usr-local-ffmpeg.txt`, then run `sudo ldconfig`. Without that list, leave `/usr/local` alone.
- If a command was ever run without the settings file: `~/.cache/bloodshot`, and the compiler's default cache.
- Fonts the person added in `~/.local/share/bloodshot/fonts`.
