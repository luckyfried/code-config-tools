# Windows: a zip with a program that opens no console

**Windows support in Blood is experimental.** The official Windows guide for 0.0.25 also says desktop apps made with `ui`
passed on an earlier compiler and have not been run again since. Tell the person before you start, and trust only what
you see run on a real Windows computer.

Replace `My App` and `my-app` throughout. Commands are for PowerShell.

## 1. Set the name, icon and window mode

All three go in the app's `package.blood`:

```blood
Package {
    name: "my_app"
    version: "1.0.0"
    entry: "app.main"
    windows: Windows {
        icon: "assets/my-app.ico"
        product: "My App"
        description: "My App"
    }
    ffi: Ffi {
        windows: Link { ld_flags: ["-Wl,/SUBSYSTEM:WINDOWS"] }
    }
}
```

Merge these into the manifest that is there; keep its `deps` and other fields.

- `/SUBSYSTEM:WINDOWS` tells Windows that the program needs no console. Without it, a console window opens beside the app.
  Blood keeps `main` as the start of the program, so the code does not change.
- `icon` is one `.ico` file inside the package, up to 4 MiB. Include several sizes, such as 16, 32, 48 and 256 pixels.
  Blood puts it in the program, and `ui` uses it for the window.
- `description` is a name Windows can show for the program. Use the app's name.
- Do not add your own `.res` file or manifest. That turns off the one Blood adds, which handles text encoding, long paths
  and screen scaling.

With no console, printed messages and errors go nowhere. Show failures in the window or write them to a log in the
person's data folder.

## 2. Build

```powershell
blood build app.main -o build\my-app.exe
```

For a computer without AVX2:

```powershell
$env:BLOOD_CPU = "x86-64"
blood build app.main -o build\my-app.exe
Remove-Item Env:BLOOD_CPU
```

Windows on ARM is cross-compiled only and untested by Blood's own checks.

## 3. Check the program file

Use a Visual Studio developer prompt, which has `dumpbin`:

```powershell
dumpbin /headers build\my-app.exe | Select-String subsystem
dumpbin /dependents build\my-app.exe
```

**Subsystem.** Correct: `2`, Windows GUI. Wrong: `3`, Windows CUI, which opens a console. LLVM's
`llvm-readobj --file-headers` shows the same as `IMAGE_SUBSYSTEM_WINDOWS_GUI` or `IMAGE_SUBSYSTEM_WINDOWS_CUI`. Ignore the
separate "subsystem version" line.

**DLLs.** Sort every name in the list:

| DLL | Who brings it |
|---|---|
| `KERNEL32`, `USER32`, `GDI32`, `D3D12`, `DXGI`, `DWRITE`, `DCOMP`, `DWMAPI`, `IMM32`, `OLE32`, `OLEAUT32`, `WS2_32`, `BCRYPT`, and names starting `api-ms-win-` | Windows 10 and 11 |
| `VCRUNTIME140.dll` or another name starting `VCRUNTIME` or `MSVCP` | **Not part of Windows.** See below. |
| `VCRUNTIME140D.dll`, `MSVCP140D.dll`, `ucrtbased.dll` | Debug libraries. They may not be shared. Fix the build. |
| Anything else | Find out who supplies it. If Microsoft documents it as part of Windows, such as `SHELL32` or `HID`, leave it out. Otherwise put it beside the program. |

Blood links Microsoft's C runtime as DLLs, so expect `VCRUNTIME140.dll`. Your computer has it because the build tools
installed it. A clean computer may not, and the app then stops with a message that the file was not found. Choose one:

- **Put it beside the program.** Windows looks in the program's own folder before the system folder. Copy it from
  `%VCToolsRedistDir%`, under the folder for the right processor. Microsoft allows this for files on its redistributable
  list and for licensed Visual Studio users, so have the person confirm their license. You must then ship updates to it.
- **Have the other person install Microsoft's Visual C++ Redistributable** for their processor. Microsoft prefers this. It
  is one more step for them, and it must be as new as your build tools. Link to Microsoft's own page.

Never take a DLL from a download site.

## 4. Pack

Put everything in one folder, then zip that folder:

```text
stage\my-app\
  my-app.exe
  vcruntime140.dll    if you chose to include it
  fonts, pictures and other files the app reads
```

```powershell
Compress-Archive -Path stage\my-app -DestinationPath my-app-1.0.0-windows-x64.zip -Force
```

Start with an empty `stage` each time. `Compress-Archive` leaves out hidden files.

## 5. Check the finished file

```powershell
$t = Join-Path $env:TEMP (New-Guid)
Expand-Archive my-app-1.0.0-windows-x64.zip -DestinationPath $t
$old = $env:APPDATA, $env:LOCALAPPDATA
$env:APPDATA = $env:LOCALAPPDATA = $t
$p = Start-Process "$t\my-app\my-app.exe" -ArgumentList '--headless-render',"`"$t\shot.png`"",'--frames','20' -Wait -PassThru
$env:APPDATA, $env:LOCALAPPDATA = $old
$p.ExitCode
Test-Path "$t\shot.png"
```

Use `-Wait`. PowerShell does not wait for a program without a console, so without it you would check for the picture too
early. Then look at the picture.

Next, double-click `my-app.exe` in Explorer. Correct: exactly one window, with the app's icon in Explorer, on the window
and in the taskbar. Wrong: a black console window, even for a moment. Starting it from a terminal does not test this. If
Explorer shows an old icon, copy the program to a new folder and look again before changing the build.

Repeat on a clean Windows computer or virtual machine without Visual Studio. Only that finds a missing
`VCRUNTIME140.dll`.

## 6. What the person sees

An unsigned program from the internet brings up "Windows protected your PC". Steps for the note:

1. Right-click the zip and choose **Extract All**. Do not run the app from inside the zip.
2. Open the folder and double-click `my-app.exe`.
3. If the warning appears, choose **More info**, then **Run anyway**.

Say truthfully:

- Every new unsigned version starts with no reputation, so the warning returns with each update.
- A work computer may not offer **Run anyway**.
- Windows 11's Smart App Control can block an unsigned app outright. Do not tell the person to turn it off.
- A self-signed certificate brings the same warning as none. A paid certificate shows the publisher's name, but the warning
  can still appear until enough people have used the app. The more expensive EV kind no longer skips it. Apps from the
  Microsoft Store show no warning.

To update, they quit the app, extract the new zip into a new folder and open the app from there. If the old version saved
beside the program, they first copy that data from the old folder into the data folder. They delete the old folder only
after the new app shows their data.
