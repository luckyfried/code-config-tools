---
name: bloodshot-setup
description: "Get Bloodshot, the code-first film studio, ready on a Mac, Linux or Windows computer: a source checkout at one known commit, everything it needs installed, proof of what draws the pictures (the graphics card, or the processor when there is no card), and a first picture. Use when a person wants to make a film with Bloodshot and it is not set up, needs updating or removing, or renders slowly."
---

# Set up Bloodshot

Bloodshot films are compiled from a source checkout. The standalone command line download only runs the viewer, so
it is not enough to make a film. This skill ends with five things proven: the commit, the tools, FFmpeg, what draws the
pictures (the graphics card, or the processor when there is no card), and a picture you have looked at.

Written against Bloodshot commit `e2038dcbe22ec055c84032d3ac87e0c244e913f1` (version 0.1.0, which pins the Blood
0.0.23 compiler). Bloodshot promises no compatibility before 1.0. Once a checkout exists, read its own
`docs/setup.md` and follow it wherever it disagrees with this skill.

Setup installs its own Blood compiler inside the checkout. Do not install Blood separately.

## Files for each system

Read only the one for this computer, then `graphics-card.md` at step 5.

- macOS: [references/macos.md](references/macos.md)
- Linux (Debian, Ubuntu, Fedora, Arch): [references/linux.md](references/linux.md)
- Windows: [references/windows.md](references/windows.md)
- Proving which card drew the frame, and repairing it: [references/graphics-card.md](references/graphics-card.md)

Never give one system's or one distribution's commands to another. For a Linux distribution not covered, use the
requirement list in `docs/setup.md` and look each package up in that distribution's own index.

## 1. Check the computer can do it

| System | Supported by the official docs | Check |
| --- | --- | --- |
| macOS | 15 or later, Apple Silicon only | `sw_vers -productVersion`; `uname -m` prints `arm64` |
| Linux | x86_64 with AVX2 and BMI2, glibc 2.27 or later | `uname -m`; `grep -m1 -ow avx2 /proc/cpuinfo`; `grep -m1 -ow bmi2 /proc/cpuinfo`; `ldd --version` |
| Windows | x64, experimental | `$env:PROCESSOR_ARCHITECTURE` prints `AMD64` |

If the computer fails a row, stop and say so. An Intel Mac cannot do this. In a macOS terminal running under
Rosetta, `uname -m` prints `x86_64` on Apple Silicon; `sysctl -n hw.optional.arm64` printing `1` tells them apart.
Then run every command from a native shell (`arch -arm64 /bin/zsh`), because setup picks its compiler by `uname`.
The docs list a Linux arm64 compiler, but the Linux steps here are for x86_64 only.
Tell a Windows person before starting that support is experimental.

The official docs state no disk space and no setup time. Say that, and do not invent a figure. Show the free space
in the chosen folder, and say that the first run of a film compiles it.

## 2. Agree the folder and the administrator steps

Ask the person for one folder to hold everything. Use a path without spaces, and a short one on Windows. Below it is
`STUDIO`: replace it with the real path. The checkout is `STUDIO/bloodshot`. If the chosen folder already holds files
this setup did not make, create a new, empty folder inside it and use that as `STUDIO` for the whole installation.

These need administrator rights. List the exact commands you plan to run, say what each changes, and get a yes
before the first one. Never run a `sudo` command the person has not seen.

- macOS: installing the Command Line Tools.
- Linux: distribution packages, and copying FFmpeg to `/usr/local` when the distribution's is too old.
- Windows: Visual Studio Build Tools, and the LLVM and Git installers when installed for all users.

Everything else runs as the ordinary user. If the person says no, do the steps that need no rights, then name what
is still missing. Do not call that ready.

## 3. Get the source at one commit

If git is missing, install it first from the system's reference file.

```sh
cd STUDIO
git clone https://github.com/anomalyco/bloodshot.git
cd bloodshot
git checkout --detach e2038dcbe22ec055c84032d3ac87e0c244e913f1
git rev-parse HEAD
```

On Windows use the clone command in `references/windows.md` instead, which keeps the scripts' line endings.

Use another commit only when the person asks for it. The last command must print the full hash you chose.

If a `bloodshot` folder already exists and this setup did not make it, leave it alone and run nothing in it. A clean
`git status` proves little: git ignores `.toolchain/`, `pkg/` and `target/`, and Bloodshot runs code from them. Use
a new, empty `STUDIO` as in step 2.

**The checkout's own skill is the authority.** Read `skills/bloodshot/SKILL.md` and the references it names from
this checkout. Many of its links point at files elsewhere in the checkout, so a copy installed anywhere else is
incomplete, and may describe another commit. When another copy exists, compare it:

```sh
git diff --no-index -- PATH_TO_THE_OTHER_COPY skills/bloodshot
```

No output means they match. Any difference means: follow the checkout's files, and tell the person the other copy
differs. Before using a command you saw only in the other copy, find it in the checkout's docs or
in `scripts/bloodshot`.

## 4. Install, then run setup

Follow the system's reference file up to and including setup. Two rules hold everywhere:

- Before setup, these must be unset unless the person set them on purpose, because they override what setup installs
  or how films are drawn: `BLOOD_BIN`, `BLOOD_STD_STORE`, `BLOODSHOT_TRACE`, `BLOODSHOT_WGPU_BACKEND`.
- Setup must exit 0. It downloads the compiler and its packages and checks their SHA-256 itself. A checksum failure
  is a stop: report it, never bypass it.

If setup was interrupted, a folder `.toolchain/.install-*` may remain. Confirm no other setup is running before
removing it, then run setup again. If setup says `pkg/` is incomplete, move that folder aside (do not delete it) and
run setup again.

On Linux, setup proves only that headers and libraries exist. It does not check the FFmpeg version, `glslc`, the
Vulkan driver, or which card is used. "Setup complete" is not the end.

### FFmpeg check

On Linux, Bloodshot needs FFmpeg 8.0 or later with the `zscale` filter, and 8.1 or later for ProRes alpha tagging.
Software H.264 and HEVC export needs the `libx264` and `libx265` encoders. Windows setup brings its own 8.1.3. macOS
setup needs none. The reference file has the commands and the way to get a pinned build. The `ffmpeg` program and the
development headers can come from different installations, so on Linux check both.

| FFmpeg | libavcodec | Result |
| --- | --- | --- |
| 7.1 | 61 | too old |
| 8.0 and 8.1 | 62 | right |
| 9.x | 63 | allowed by "8.0 or later", but newer than the 8.1.3 Bloodshot tests with; step 6 decides |

A working `ffmpeg -version` alone is not a pass.

## 5. Prove which card draws

Follow [references/graphics-card.md](references/graphics-card.md) with a 3D film. It gives the lines to look for on
each system and what each means. Record exactly one outcome:

- **On the card**: the evidence names the person's card for a frame that was just drawn.
- **On the processor, card present**: the computer has a card that is not used. Tell the person plainly that films
  will render slowly until it is fixed, work through the causes, and draw again.
- **On the processor, no card**: the computer has none. Tell the person in one sentence: "This computer has no graphics
  card, so films are drawn on the processor and take longer." Record it and continue. No later step asks about a card.
- **Not proven**: no evidence either way. This is never "ready".

## 6. Draw and look at a picture

In PowerShell use `.\scripts\bloodshot.cmd` in place of `./scripts/bloodshot`. Delete any older picture of the same
name first, so an old one cannot pass for a new one.

```sh
./scripts/bloodshot verify copper_relay
./scripts/bloodshot frame copper_relay f90 target/first-2d.png
```

1. `verify` must exit 0 and report `CLEAN` across 150 frames. It checks the film on the processor and draws no
   picture, so `CLEAN` says nothing about the card.
2. `frame` must exit 0 and write the file.
3. Open this picture and the 3D one from step 5 and look at them. The 2D film shows discs joined by a line on a dark
   ground, with a line of text. The 3D film shows a glazed cup. A black, blank or torn picture, or boxes in place of
   letters, is a failure even when the command exits 0.
4. Show the person the pictures.

On Linux and Windows, also export the short film once, since a wrong FFmpeg shows there:

```sh
./scripts/bloodshot render copper_relay target/first.mp4 --backend ffmpeg
ffprobe -v error -show_entries stream=codec_name,codec_type target/first.mp4
```

It must exit 0 and list one video and one audio stream. On Windows, run `.\target\win\bin\ffprobe.exe`, and with an
`lgpl` FFmpeg build use `--backend nvenc` or `--backend mf` in place of `--backend ffmpeg`.

## 7. Report

Give the person this with the real values, and leave out nothing that failed. Save it as `STUDIO/setup-report.txt` too:
later steps read the graphics card line there and do not ask again.

```text
Folder:         STUDIO <new, or already there>; put in it: <every name this setup added>
Commit:         <git rev-parse HEAD>
System:         <name, version, processor type>
Compiler:       <the "Blood ... ready" line from setup>
FFmpeg:         <program version; header major; zscale yes/no; libx264 and libx265 yes/no; or "not needed">
Graphics card:  <card name>: <one of the four outcomes>, <the evidence line>
2D drawing:     <evidence, or "not reported by Bloodshot; inferred from ...">
Verify:         CLEAN, 150 frames
Pictures:       <paths>; looked at: <what they show>
Outside folder: <every item installed or written elsewhere>
Not done:       <anything skipped, refused or unproven>
```

Say "ready" only when the commit, FFmpeg, verify, picture and export checks pass and the card outcome is "On the
card" or "On the processor, no card". With "On the processor, card present", say it works but is slow, and why.

Then hand over to the checkout's `skills/bloodshot/SKILL.md`, starting with its `references/first-film.md`. The
person's films go inside the checkout, in `src/examples/flagship/<name>.blood`.

## Update later

The source and the installed tools move together. Updating one alone gives a mismatched pair.

1. Record `git rev-parse HEAD` and `git status --short`. The person's own films are new or changed files here: copy
   them out, or commit them to a branch of their own, before moving.
2. Note the contents of `scripts/BLOOD_SHA`. Run `git fetch origin`, then `git checkout --detach NEW_COMMIT`.
3. If `scripts/BLOOD_SHA` changed, move `pkg/` aside. Setup keeps a complete `pkg/` even when it is from the old
   version.
4. Read the new `docs/setup.md` for changed requirements, `wgpu-native` and FFmpeg above all.
5. Run setup again, then the checks in steps 4 to 7 in full. Remove the old `pkg/` only after they pass.

To go back, check out the recorded commit and repeat 3 and 5.

## Remove it

Show the list and ask first. The person's films in `src/examples/` and everything rendered into `target/` go with the
checkout, so ask what to save.

1. Read the "Outside the chosen folder" list in the system's reference file. Remove what this setup added, while
   `STUDIO` still exists: one step needs its file lists.
2. Delete the checkout, and the files and folders this setup put beside it in `STUDIO`. Never delete `STUDIO` with
   anything else in it: remove it only when this setup created it and it is now empty.
3. Leave compilers, drivers, fonts and system packages unless the person asks: other programs may use them.
