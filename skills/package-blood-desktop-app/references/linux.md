# Linux: an AppImage that carries the graphics library

Replace `My App` and `my-app` throughout. Examples are for x86-64; on ARM use `aarch64` and that build's files.

Contents: [who brings what](#1-who-brings-what) · [build](#2-build) · [folder](#3-lay-out-the-folder) ·
[libraries](#4-point-the-program-at-its-library) · [check libraries](#5-check-the-libraries) · [pack](#6-pack) ·
[check the file](#7-check-the-finished-file) · [what the person does](#8-what-the-person-does)

## 1. Who brings what

The official `ui` build links `libwgpu_native.so` and looks for it in `/usr/local/lib`, or in the folder your compiler
wrapper named. The other computer has neither.

| Library | Who brings it |
|---|---|
| `libwgpu_native.so` | **The package.** Systems do not come with it. |
| Any other library you installed by hand or built yourself | **The package.** |
| Vulkan loader (`libvulkan.so.1`) and the graphics driver | The system. They must match its graphics hardware. |
| `libc`, `libm`, `libpthread`, `libdl`, `ld-linux`, `libgcc_s`, `libstdc++` | The system |
| Display: `libwayland-client`, `libxcb` | The system |
| Text: `libfontconfig`, `libfreetype`, `libharfbuzz` | The system |
| `libxkbcommon`, `libxcb-randr`, `libdbus-1` | Usually the system. The AppImage project's list of system libraries does not name them, so check the oldest system you promise. Bundle one only if it is missing there. |

Do not bundle the system's rows to be safe. A bundled `libc`, display library or driver can stop the app on another
computer.

The Vulkan loader is opened while the program runs, so `ldd` does not show it. If it or a driver is missing, no window can
open. A computer without a graphics card can use a software driver (`mesa-vulkan-drivers` on Debian and Ubuntu). Step 7
shows what a missing driver looks like.

## 2. Build

Build on the oldest Linux you want to support. A program built on a newer one may need that system's C library version,
and on an older one it stops with `version 'GLIBC_...' not found`. The note names the oldest system it starts on.

**List every install first.** Check what is already there, give the person the rest in one list, say that the packages and
the copy into `/usr/local` need administrator rights, and get a yes. These are the Debian and Ubuntu package names; other
systems name them differently.

| For | Install |
|---|---|
| Compiler | Clang 19 or newer, for example `clang-19`. Nothing if `clang --version` already says 19 or newer. |
| Window and text libraries | `libwayland-dev libxcb1-dev libxkbcommon-dev libfreetype-dev libharfbuzz-dev libfontconfig-dev` |
| Packaging tools | `patchelf`, `desktop-file-utils` (gives `desktop-file-validate`), `binutils` (gives `objdump`) |
| Vulkan driver and loader | `mesa-vulkan-drivers` on a computer without a graphics card; it brings the loader. With a card, keep its own driver and add only the loader, `libvulkan1`, if it is missing. |
| Checks, only on a computer with no display | A virtual display, such as `xvfb`. For the update test with no person, also a tool that sends clicks and keys, such as `xdotool`, and one that takes a picture of the screen. |
| Downloads from GitHub, not packages | `gfx-rs/wgpu-native`, `AppImage/appimagetool` and `AppImage/type2-runtime`, each from its releases page |

If the system offers no Clang 19 or newer, tell the person before adding another package source.

Set up the graphics library and the `BLOOD_CC` wrapper as the `ui` package's README says, with the two changes below. To
find that README, run `blood pkg info ui` in the project: the `cached` line is the package's folder.

- **`prefix`:** set it to `/usr/local`. The headers go in `/usr/local/include/webgpu/` and the library in `/usr/local/lib/`.
- **Compiler:** the README's wrapper runs plain `clang`. If `clang --version` says 19 or newer, leave it. If there is no
  `clang`, or it is older, change that word to the compiler you installed, for example `clang-19`.

Blood refuses to build a downloaded `ui` with headers from a folder of the person's own. Copying the headers
and library into `/usr/local` needs administrator rights, so ask the person first. In the wrapper, keep
`-DUI_LINUX_HAS_WGPU=1`: with that, a missing header stops the build. Without it you can get a program that builds
and passes tests but can never open a window.

Use the library version the `ui` README names (v29 for Blood 0.0.25). Take the release build for the right processor from
a fixed version on the `gfx-rs/wgpu-native` releases page, and write down its version and SHA-256.

```sh
BLOOD_CC="$PWD/wgpu-cc" blood build app.main -o build/my-app
```

Name the program after the window's opening title, in lowercase with dashes for spaces: `My App` gives `my-app`. Under
Wayland, `ui` makes the window's app id from the title this way. Under X11 it uses the program's file name. With one name,
both match the desktop file below.

## 3. Lay out the folder

Start from an empty folder every time.

```text
AppDir/
  AppRun -> usr/bin/my-app
  my-app.desktop
  my-app.png
  .DirIcon -> my-app.png
  usr/bin/my-app
  usr/lib/libwgpu_native.so
  usr/share/...              fonts, pictures and other data
  usr/share/licenses/...     license text of each bundled library
```

Copy the real library file, not a link to it (`cp -L`). If the program asks for a versioned name, use that name.
`patchelf --print-needed` shows what it asks for. If the library's download has no license text, take it from the library's
own source at the same tag.

The icon is a square PNG, 256 by 256. `my-app.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=My App
Exec=my-app
Icon=my-app
Terminal=false
Categories=Utility;
StartupWMClass=my-app
```

`Icon` has no file extension. Pick a category from the freedesktop list. There must be exactly one `.desktop` file at the
top. Run `desktop-file-validate AppDir/my-app.desktop`. It must print no error.

## 4. Point the program at its library

`$ORIGIN` means "the folder this program is in". A Blood manifest refuses it on Linux, so set it after the build:

```sh
patchelf --set-rpath '$ORIGIN/../lib' AppDir/usr/bin/my-app
patchelf --print-rpath AppDir/usr/bin/my-app
patchelf --print-needed AppDir/usr/bin/my-app
```

- Keep the single quotes. Without them the shell replaces `$ORIGIN` with nothing.
- The second line must print `$ORIGIN/../lib` and nothing else. `/usr/local/lib` or a home folder left there hides a
  missing library on your computer.
- In the third, no entry may contain `/`. Such an entry ignores the search path. Fix it with
  `patchelf --replace-needed <old> <file name in usr/lib> AppDir/usr/bin/my-app`.
- This path serves only the program's direct needs. If a bundled library needs another bundled library, set
  `--set-rpath '$ORIGIN'` on it too.

Do not use a start script that sets `LD_LIBRARY_PATH`. Every program the app starts would inherit it.

## 5. Check the libraries

Run this on a copy in a folder outside the project and outside `/usr/local`:

```sh
env -u LD_LIBRARY_PATH ldd AppDir/usr/bin/my-app
env -u LD_LIBRARY_PATH ldd AppDir/usr/lib/libwgpu_native.so
```

| You see | Meaning |
|---|---|
| `libwgpu_native.so => <copy>/usr/bin/../lib/libwgpu_native.so` | Correct |
| `not found` | Missing from the package, or the search path is wrong |
| A bundled library `=>` a path outside the copied `AppDir` | It works only on your computer |
| No `libwgpu_native` line | Either it was linked into the program, which is fine if the picture in step 7 renders, or the build has no renderer, which is not |

Everything else must be a system library from the table in step 1, in the system's own folders.

To see that the check can fail, rename the bundled library and run it again. It must no longer pass. Put it back.

Then find the newest libc the package needs:

```sh
objdump -T AppDir/usr/bin/my-app AppDir/usr/lib/libwgpu_native.so | grep -o 'GLIBC_[0-9.]*' | sort -Vu | tail -n 1
```

The other computer's `ldd --version` must be at least that. Put the oldest system that meets it in the note.

## 6. Pack

Use `appimagetool` from a fixed release of `AppImage/appimagetool` on GitHub. By default it downloads the latest runtime as
it packs. Download a fixed runtime yourself from the releases of `AppImage/type2-runtime`. Check each file's SHA-256
against its releases page where one is shown, write both down, and pass the runtime:

```sh
chmod +x ./appimagetool-x86_64.AppImage
ARCH=x86_64 ./appimagetool-x86_64.AppImage --runtime-file ./runtime-x86_64 AppDir My_App-1.0.0-x86_64.AppImage
```

If those tools cannot be used, make `my-app-1.0.0-linux-x86_64.tar.gz` from the same folder with `tar`. It keeps links
and permissions. The person unpacks it and runs `AppRun`.

## 7. Check the finished file

Copy only the finished file to an empty folder:

```sh
t=$(mktemp -d)
cp My_App-1.0.0-x86_64.AppImage "$t" && cd "$t"
chmod +x My_App-1.0.0-x86_64.AppImage
./My_App-1.0.0-x86_64.AppImage --appimage-extract
env -u LD_LIBRARY_PATH ldd squashfs-root/usr/bin/my-app
XDG_DATA_HOME="$t" ./My_App-1.0.0-x86_64.AppImage --headless-render "$t/shot.png" --frames 20
XDG_DATA_HOME="$t" timeout 20 ./My_App-1.0.0-x86_64.AppImage --frames 1
```

- `ldd` must pass step 5 again, with paths inside `squashfs-root`.
- The first run writes the picture and needs no display, but it does need a Vulkan driver. Look at the
  picture. It shows the app after its first control was pressed.
- The second needs a display. It must end by itself with exit code 0; `124` means the time ran out.
- With no display, run the second on a virtual one. With the `xvfb` package, put `xvfb-run -a` in front of `timeout`:

  ```sh
  XDG_DATA_HOME="$t" xvfb-run -a timeout 20 ./My_App-1.0.0-x86_64.AppImage --frames 1
  ```

  This does not replace looking at the window on a real desktop. On a real desktop, leave it out.
- If it says FUSE is missing, for example in a container, add `--appimage-extract-and-run` as the first argument. Report
  that you did. Newer runtimes do not need `libfuse2`; older ones do.
- `ui linux: built without the wgpu-native v29 renderer` means step 2 went wrong. Packaging cannot fix it.

**No Vulkan driver.** The picture run writes no picture and prints a line starting `ui wgpu: no adapter`. The window run
prints:

```text
ui wgpu: no Vulkan graphics adapter; install a Vulkan driver and loader (libvulkan.so.1)
ui linux: no Wayland (WAYLAND_DISPLAY) or X11 (DISPLAY) display to open a window on
```

The first line is the cause: install the driver. The second is misleading when it follows the first, because it is printed
even when there is a display. When the second line stands alone, no display could be opened.

**Update test with no person and no desktop.** Keep one virtual display running for both versions, and start each without
`--frames`. Send the clicks and keys that save something. To quit, click an empty part of the window and press
Ctrl+Q, which `ui` treats as quit. The program must then end by itself with exit code 0. If a time limit ended it, it was
not quit: run it again.

Then repeat these checks on a clean computer or virtual machine without the graphics library in `/usr/local/lib`.

## 8. What the person does

1. Download the file.
2. Allow it to run: in the file's Properties, turn on running it as a program, or run `chmod +x <file>`.
3. Double-click it.

An AppImage does not add itself to the applications menu, and its window may show a generic icon until it is added. If
they want a menu entry, give these steps for their file's real location:

- Copy the desktop file to `~/.local/share/applications/my-app.desktop`, and set `Exec=` to the AppImage's full path (in
  double quotes if it has spaces).
- Copy the icon to `~/.local/share/icons/hicolor/256x256/apps/my-app.png`.

Open the app from the menu and check that the window uses that name and icon. Desktops differ, so report which one you
tried.

To update, they quit the app and replace the file, after any data saved beside an earlier version is copied into the
data folder. If the new file has a different name, the menu entry's `Exec=` must
change too.

Limits to pass on: `ui` on Linux has no screen reader support, and no input method under Wayland, which some languages
need for typing. The official `ui.desktop` package (file dialogs, notifications, stored credentials) is unsupported on
Linux.
