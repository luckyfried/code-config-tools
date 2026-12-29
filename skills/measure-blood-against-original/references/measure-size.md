# Measure size like for like

Size the release builds you timed. Work on copies in two new directories. A stripped copy may no longer run (see macOS), and the originals must stay as they were timed.

## What each release build already has removed

| Build | State when it leaves the compiler |
|---|---|
| Blood executable, Linux | Symbols removed |
| Blood executable, macOS | Local symbols removed, others kept |
| Blood executable, Windows | No debug file and no debug data in the program |
| Blood static library | Not stripped |
| Blood built with `--symbols` | Symbols kept; do not size this one |
| cargo release | Not stripped, unless the profile sets `strip` |
| Go | Symbols and debug data kept, unless built with `-ldflags="-s -w"` |
| clang, gcc | Symbols kept |

So always strip both copies with the same command, even if one was stripped already. The size of an already stripped file should barely move; if it drops a lot, find out why.

## Linux

```sh
strip --strip-all ./size-old/mytool
strip --strip-all ./size-new/mytool
wc -c ./size-old/mytool ./size-new/mytool
readelf -d ./size-new/mytool
```

- For a shared library use `strip --strip-unneeded` on both. For a static library use `strip --strip-debug`: `--strip-all` removes symbols the linker needs.
- `NEEDED` lines in the `readelf` output are the shared libraries the file loads. Do this for both sides. `readelf` only reads the file. `ldd` can run code from the file, so use it only on programs you trust.
- The C library is part of the system on ordinary distributions, but its version matters: a program built against a newer one may not start on an older system. `objdump -T ./size-new/mytool | grep -o 'GLIBC_[0-9.]*' | sort -Vu | tail -1` prints the newest version it asks for. Name the system you built on. Some small container images have a different C library or none. If either side ships in a container, compare the images too.

## macOS

```sh
strip -x ./size-old/mytool
strip -x ./size-new/mytool
wc -c ./size-old/mytool ./size-new/mytool
otool -L ./size-new/mytool
```

- `strip` changes the file, which breaks its code signature. Use these copies for size only. A stripped file you intend to ship must be signed again and tested again.
- Compare one processor type with one processor type. A universal file holds two programs. `lipo -info` shows which it is.
- Libraries under `/usr/lib` and `/System` come with macOS. Anything else in the `otool -L` list has to be delivered with the program and counted.

## Windows

```powershell
(Get-Item .\size-old\mytool.exe).Length
(Get-Item .\size-new\mytool.exe).Length
dumpbin /DEPENDENTS .\size-new\mytool.exe
```

- With the Microsoft linker, debug data goes into a separate `.pdb` file, never into the `.exe`. There is nothing to strip. Do not count the `.pdb` on either side, and do not ship it by accident.
- Go and the GNU toolchains keep symbols inside the `.exe`. Build Go with `-ldflags="-s -w"`, and run the same `strip` on both copies when a GNU toolchain made one of them.
- `dumpbin` comes with the Visual Studio build tools. If its list names `VCRUNTIME140.dll`, the program needs the Microsoft Visual C++ runtime, which not every computer has. Blood programs built for Windows link to it. Count its installer, or the DLL if you deliver that beside the program. Check the original for the same need.

## The file a person downloads

Pack both sides with the same program and the same setting, and include exactly the files a person gets. Pack the release files, signed where the system needs it, not the stripped copies:

```sh
tar -czf old.tar.gz -C ./release-old .
tar -czf new.tar.gz -C ./release-new .
wc -c old.tar.gz new.tar.gz
```

On Windows use `Compress-Archive` for both. If the product has a real installer, size the two real installers instead.

## What else each side needs

| Side | Count as well, unless it is in the download |
|---|---|
| Rust, Go, C | Shared libraries that are not part of the system; data files |
| Python | The Python installation, and every installed package the program imports |
| TypeScript | The runtime (such as Node.js), and the production packages in `node_modules` or the bundle |
| TypeScript as a single executable | The one file. The runtime is already inside it, so do not add it again |
| Blood | Shared libraries that are not part of the system; the C++ runtime on Windows; data files |

Give two totals when a runtime is involved: "on a machine that already has the runtime", and "on a machine with nothing installed". Leaving the runtime out silently favors the original. Counting it silently as if everyone must download it favors Blood. Show both.

When the Blood code is a library inside an app that keeps its runtime, the runtime does not go away. The honest figure is the size of the whole app before and after the change. It may well grow.

**Check it.** Copy the packed file to a clean machine or container with the oldest system you support, unpack it, and run it on one measured input. The output must match the report by the same comparison: the same SHA-256, taken after sorting the lines if the report sorted them. If it does not start, something it needs is missing from your count.

## Report

Exact bytes for both sides, then the difference. If Blood is larger, write "larger". A difference in the packed size smaller than 1% is "about the same".
