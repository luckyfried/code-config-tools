---
name: package-blood-desktop-app
description: "Turns a finished Blood window program (built with the ui package) into one file another person can open on macOS, Linux or Windows, with its own name and icon, and keeps their data across updates. Use when someone wants to share, send, install or release a Blood desktop app, or when a copied program will not start on another computer. Not for web, phone or terminal programs."
---

# Package a Blood desktop app

Goal: one file that opens on a computer that has never had Blood on it.

Written against Blood 0.0.25. Run `blood --version` first. Where this skill and `blood guide <topic>` disagree, follow
the guide and tell the person.

## 1. Find out who will open it

Ask, or read from the request:

| Fact | Why it matters |
|---|---|
| macOS, Linux or Windows | One package per system. |
| Processor: Apple silicon, Intel/AMD, other ARM | One build per processor. |
| System version | macOS builds need 15.0 or newer by default. A Linux build may not start on a system older than the one it was built on. |
| Age of an Intel/AMD computer | The default build needs AVX2: Intel Haswell, AMD Zen, or newer. |

If the person does not know, build for the common case, and put its limits in the hand-over note.

What Blood itself supports:

- Tested: macOS on Apple silicon, Linux on x86-64.
- macOS on Intel: cross-compiled only, not tested by Blood's own checks.
- Linux on ARM: built and lightly tested.
- **Windows is experimental.** On ARM it is cross-compiled only. Say so before you start and again in the note.

Build each package on the system it is for. You need that system anyway to check the result.

## 2. Get the app ready

Fix these in the source before packaging. Packaging cannot repair them.

**Data goes in the person's own folder, never beside the program.** An update replaces the program's folder. On Linux an
AppImage is read-only, and on macOS a write inside the app breaks its signature.

| System | Folder |
|---|---|
| macOS | `~/Library/Application Support/<app id>/` |
| Linux | `$XDG_DATA_HOME/<app id>/`, or `~/.local/share/<app id>/` when that is unset, empty or not absolute |
| Windows | `%APPDATA%\<app id>\`; use `%LOCALAPPDATA%` for large or computer-specific files |

`std.sys.config_dir()` gives `%APPDATA%` on Windows, or a fallback when that is unset. On macOS and Linux it gives the
settings folder (`$XDG_CONFIG_HOME` or `~/.config`), so it is not enough alone:

```blood
/// The app's folder in the person's data area. None when the system names no home folder.
fn app_data_dir(id: str) -> Option<str> needs { std.sys.Env } {
    match std.os.target() {
        .MacOs => {
            let .Some(home) = std.sys.home_dir() else { return .None }
            .Some(std.path.join_in(.Posix, home, "Library/Application Support/$id"))
        }
        .Windows => {
            let .Some(base) = std.sys.config_dir() else { return .None }
            .Some(std.path.join_in(.Windows, base, id))
        }
        _ => {
            if std.sys.Env.var_non_empty("XDG_DATA_HOME") is .Some(base) {
                if std.path.is_abs_in(.Posix, base) { return .Some(std.path.join_in(.Posix, base, id)) }
            }
            let .Some(home) = std.sys.home_dir() else { return .None }
            .Some(std.path.join_in(.Posix, home, ".local/share/$id"))
        }
    }
}
```

Run `blood check` after adding it. Then:

- Create the folder on first run, with any missing parent: `std.sys.Fs.make_dir_all`.
- Save with `std.sys.Fs.write_atomic`, so a save cut off halfway leaves the old file whole.
- If no folder is found or a save fails, show it in the window. Never fall back to the program's folder.
- Choose the app id once and never change it. A new id looks like lost data.
- If an earlier version saved beside the program, do not count on the new app to find that data. With the app quit, find
  the data, copy it into the data folder, and see it in the new app before the old copy is replaced or deleted.
- A newer version must read files an older version wrote.

**Files the app reads** (fonts, pictures, sounds) must be inside the package and found from the program's own location.
Search the source for absolute paths and for paths relative to the current folder. An app started by a double-click does
not start in the project folder and may not have the terminal's environment variables. Unless the app names its own font,
`ui` draws with the fonts of the computer it runs on: bundle a font, or look at the app on a computer with few fonts.

**Arguments.** The `ui` window code reads `--headless-render <file.png>` and `--frames <n>` itself. If the app parses
arguments, let it ignore these two.

**Exit code.** `ui.run` returns `2` when no window could open. Have `main` pass that on as the exit code, so a failed
start is visible.

## 3. Build

First read the system's reference in step 4. If the build or the checks need something this computer lacks, tell the
person everything you will install, in one list, and get a yes before the first install.

```sh
blood check
blood test
blood build app.main -o build/my-app
```

- `blood build` makes a release build unless you pass `--dev`. Never package a `--dev` build.
- Pin the compiler with `toolchain: "X.Y.Z"` in the manifest and keep `package.lock`, so the next update is built the
  same way. On a computer that has not built this app before, run `blood pkg fetch` first. Add `--frozen` to build only
  from what is locked.
- Leave out `--symbols`. If a `.dSYM` folder appears beside the program, keep it for yourself and do not ship it.

For an older Intel/AMD computer:

```sh
BLOOD_CPU=generic blood build app.main -o build/my-app-older
```

`generic` runs on any processor of that kind and may be slower. Never use `BLOOD_CPU=native` for a package: it builds for
your processor only. A cross-architecture build ignores every `BLOOD_CPU` value except `generic`. The sign of a wrong
choice is "Illegal instruction", or on Windows an app that closes at once. Only a run on the older computer proves the fix.

## 4. Package

Read the one for the system and follow it:

- [macOS](references/macos.md): an `.app` in a disk image
- [Linux](references/linux.md): an AppImage carrying the graphics library
- [Windows](references/windows.md): a zip with a program that opens no console

Put the system, processor and version in the file name. Build the package in an empty folder each time, so nothing from
the last one is left in it. Keep the previous package until the new one passes.

## 5. Check the package, not the build

Test the finished file. Copy it to an empty folder outside the project, unpack it there, and run that copy.

1. **Take a picture without a display.** On Linux this still needs a Vulkan driver:

   ```sh
   t=$(mktemp -d)
   XDG_DATA_HOME="$t" <program in the unpacked copy> --headless-render "$t/shot.png" --frames 20
   ```

   Always give this run a fresh temporary folder for its data: `XDG_DATA_HOME` on Linux, `HOME` on macOS, both `APPDATA`
   and `LOCALAPPDATA` on Windows. On Linux and Windows the run also sends key presses, which press the
   app's first control and could change the person's real data. The picture shows the app after that press.

   The file must exist, and you must look at it: the app's text, pictures and fonts. An empty or single-color picture
   fails. The program prints `saved PNG: ... (ok)` or `(FAILED)`; do not rely on the exit code alone. On Linux, no
   picture and a line starting `ui wgpu: no adapter` means the Vulkan driver is missing: see the Linux reference, step 7.

2. **Open a real window.** A headless picture does not prove this step. On Linux and Windows run it
   with `--frames 1` under a time limit (`timeout 20 <program> --frames 1` on Linux). It must end by itself with exit
   code 0. Only drawn frames count, so a higher number may never end. On macOS `--frames` does not close a real window:
   open the app, look, and quit it yourself.

   On a real desktop, install nothing extra for this. On a Linux computer with no display, run the same command on a
   virtual display, such as Xvfb; the Linux reference shows how. That proves the window opens. It does not replace
   looking at the window on a real desktop, so report that part as not run.

3. **Start it the way the person will,** with a double-click. Look for the right name, the right icon, and no extra
   terminal or console window.

4. **Run the file checks** in the system's reference: libraries on Linux, signature on macOS, subsystem and DLLs on
   Windows.

5. **Update test:** start both versions from a terminal with the variables from check 1 set to one temporary folder. On
   macOS run the program inside the `.app`, not `open`. Then:

   - Ask the person at the window to save something they will recognize in the first version, and quit the app.
   - Replace the whole package with another build, start it, and ask them to find what they saved.
   - List the data folder before and after. Data in the package's own folder is a failure even if it happens to still be
     there.

   With no person and no desktop, on Linux, do it yourself on a virtual display: send the clicks and keys with a tool such
   as `xdotool`, take a picture of the screen to see what was saved, and close the window properly, as the Linux
   reference shows. A window ended by a time limit or a kill was not quit, so it does not pass this test.

6. **Second computer:** repeat 1 to 3 on a computer or clean virtual machine that has never had Blood or the graphics
   library. Download the file there through a browser, so the system's warnings appear as they will for the person.

A pass on the building computer does not prove step 6. That computer has libraries the other one lacks. If you have no
second computer, report "not checked on a second computer", never "works everywhere".

## 6. Report the size

Measure the packaged file, the unpacked folder, and the largest parts inside it (`du -ah <folder> | sort -h` on macOS and
Linux). Name what they are: the program, the graphics library on Linux, fonts and pictures. If one part is most of the
size, say which. Give the numbers even when they are worse than last time.

## 7. Write the hand-over note

Send a short note with the file. Fill in every bracket from what you measured, and delete lines that do not apply.

```text
[App name] [version] for [system, processor, oldest system version]
File: [file name], [size]

To open it:
[the steps from the system's reference]

The first time, your computer will probably warn you, because [the app is not signed with a paid
developer identity]. [What the warning says and what to press.]
Only continue if you got this file from me.

Your data is kept in [folder].
[If an earlier version saved beside the program: before you replace or delete the old copy, quit it, copy
your data from [old place] to that folder, and check that the new app shows it.]
To update, [quit the app and replace the old one with the new one; on
Windows, the update steps from its reference].
Your data stays. Deleting the app does not delete that folder.

It will not run on: [older systems or processors]
[Linux: it needs a Vulkan graphics driver. Without one no window opens, and only a terminal shows why.]
```

Never tell someone to turn off their computer's protection. Give only the steps that allow this one app.

## 8. Report to the person you work for

- The file, its size and what it is made of.
- Each check in step 5: passed, failed, or not run and why.
- Systems and processors it was opened on, and those it was only built for.
- Whether it is signed, and the warning the other person will see.
- Anything that got worse, such as size or start time.
