# Which card drew the frame

Contents: name the card, draw a 3D frame, read the lines, 2D films, fixes on Linux, containers and remote sessions,
fixes on Windows, what to tell the person.

## Name the card first

Get the card's name from the system, to compare with what Bloodshot says.

- macOS: `system_profiler SPDisplaysDataType`
- Linux: `lspci -nn | grep -E '\[03[0-9a-f]{2}\]'`
- Windows: `Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion`

On Linux, `[03xx]` is the class number of a display device. Search for that number, not for the word "vga", which also
turns up in the names of other devices. An empty list means there is no card this system can use. Only inside a container
or WSL2 can the computer still have one that was not passed in: ask once, now, and record the answer. A virtual machine's
own display device is not a graphics card.

## Draw a 3D frame with the report on

`BLOODSHOT_GPU_INFO`, set to any value, makes Bloodshot print what it used on standard error. `celadon` is the 3D
example film. `BLOODSHOT_TRACE` must be unset: the value `cpu` forces the processor without saying so. The small size
and low sample count keep the test short even on a processor.

macOS and Linux:

```sh
./scripts/bloodshot build celadon
rm -f target/first-3d.png target/gpu.txt
BLOODSHOT_GPU_INFO=1 BLOODSHOT_SPP=8 ./scripts/bloodshot frame celadon f57 target/first-3d.png --size 640x360 --scale 1 2>target/gpu.txt
echo "exit $?"
grep -E '^(compute|trace|cinema|scene3d):' target/gpu.txt
```

Windows:

```powershell
.\scripts\bloodshot.cmd build celadon
Remove-Item target\first-3d.png -ErrorAction SilentlyContinue
$env:BLOODSHOT_GPU_INFO = "1"; $env:BLOODSHOT_SPP = "8"
.\scripts\bloodshot.cmd frame celadon f57 target\first-3d.png --size 640x360 --scale 1
$LASTEXITCODE
Remove-Item Env:BLOODSHOT_GPU_INFO, Env:BLOODSHOT_SPP
```

It must exit 0 and the picture must exist. If it failed, read all of the error output, not only those lines.

## Read the lines

**Linux and Windows need two lines together:**

```text
compute: Vulkan <card> (<driver>), type=<number>
trace: wgpu <width>x<height>, <samples> spp, ...
```

The first names the adapter that was opened. The second says the 3D picture was drawn on it. On Windows the first may
say `D3D12` in place of `Vulkan`. Type 1 is a separate card, 2 is graphics built into the processor chip, 3 is
software, 4 is unknown.

| What you see | Meaning |
| --- | --- |
| `compute:` names the person's card, type 1 or 2, and `trace: wgpu` | On the card |
| The same, but it names the weaker of two cards | On a card, not the best one: say which |
| `type=3 CPU`, or a name with `llvmpipe` or `Microsoft Basic Render Driver` | On the processor |
| `trace: CPU (software adapter: ...)` | On the processor: only a software driver was found |
| `trace: CPU (no hardware GPU adapter: ...)` | On the processor: no usable driver was found |
| `compute:` names the card, but `trace: CPU (...)` | This frame was drawn on the processor; the brackets say why |
| Windows, `compiler=fxc` | 3D runs on the processor, whatever card is named: see Windows below |
| Type 4 | Compare the name; the person's card with `trace: wgpu` is a pass |
| `compute:` without any `trace:` line, or neither | Not proven |

Some films use features only the processor version can draw: sphere clouds, active mist or smoke, and active extended
materials. They print `trace: CPU` on a healthy card. `celadon` uses none, so it is a fair test. To make a later film
stop instead of falling back, set `BLOODSHOT_TRACE=wgpu`. That still accepts a software driver, so it does not replace
reading the `compute:` line.

**macOS prints no card name.** Bloodshot asks the system for its default Metal device and has no processor version of
3D, so a 3D frame that was just drawn, with `trace:` or `cinema:` lines, was drawn by Metal. An Apple Silicon Mac has
one built-in graphics unit. Take its name from `system_profiler` and report both facts together. These are failures:
`Scene3D requires a Metal device with ray tracing`, and `MTLCreateSystemDefaultDevice returned nil`, which means this
session has no access to a graphics unit.

## Flat 2D films

- **Linux: Bloodshot prints nothing.** 2D drawing opens its own Vulkan adapter and does not report it. Never claim it
  was seen. Report the 3D result plus the list from `vulkaninfo --summary`, and label the 2D answer "inferred". 2D
  accepts only Vulkan, so when `vulkaninfo` lists exactly one adapter and it is the person's card, the inference is
  strong. When it lists several, 2D may use a different one from 3D: say so.
- **Windows: a partial answer.** Drawing `copper_relay` with the report on can print the same `compute:` line, for the
  finishing passes. The base drawing uses Direct3D 12 separately, prefers the lower-power card, and prints nothing.
- **macOS:** the same single graphics unit as 3D. A `cinema:` line shows it ran.

The official docs say some 2D effects run on the processor on Linux even with a working card. That is not a fault.

## Fix a card that is not used: Linux

```sh
vulkaninfo --summary
```

For each adapter read `deviceName`, `deviceType` and `driverName`. `PHYSICAL_DEVICE_TYPE_CPU` with `llvmpipe` is Mesa's
software driver, which runs on the processor. Work down this list, and draw the 3D frame again after each change.

1. **Driver package missing.** The card is in `lspci` but not in `vulkaninfo`. Install the Vulkan driver for that maker
   from `linux.md`; under WSL2 install none, and use the WSL2 note below. A working
   desktop does not prove a Vulkan driver is present.
2. **Driver description file missing or unreadable.** The Vulkan loader finds drivers through small JSON files (ICD
   files) in `vulkan/icd.d` folders:

   ```sh
   ls -l /usr/share/vulkan/icd.d /usr/local/share/vulkan/icd.d /etc/vulkan/icd.d ~/.local/share/vulkan/icd.d
   ```

   There must be one for the card's maker, readable by this user. Its `library_path` names the driver library: a bare
   file name is looked up in the system's library folders, a relative path starts from the JSON file, and either must
   lead to an existing file. `lvp_icd` alone means software only.
3. **A setting hides it.** `env | grep '^VK_'` should print nothing. `VK_DRIVER_FILES`, and the older
   `VK_ICD_FILENAMES`, replace the whole search. `VK_LOADER_DRIVERS_SELECT` and `VK_LOADER_DRIVERS_DISABLE` filter it.
   Ask before removing one the person set.
4. **No permission.** `ls -l /dev/dri` shows the device files and their group. If this user may not open `renderD*`,
   adding them to that group needs administrator rights and a new login. Ask first.
5. **Kernel driver and library do not match**, common after an update without a restart. With NVIDIA's driver,
   `nvidia-smi` fails and reports a version mismatch. Tell the person, and ask before restarting the computer.
6. **Still unclear.** `VK_LOADER_DEBUG=error,warn,driver vulkaninfo --summary` prints what the loader tried and refused.

If `vulkaninfo` shows the card and Bloodshot does not, run both in the same shell. A different user, container or set of
variables is the usual cause.

## Containers, virtual machines, remote sessions

- **Container.** It sees a card only if both the device and a matching driver are inside. For AMD and Intel, pass
  `/dev/dri` in and install the Mesa Vulkan driver in the image. For NVIDIA, use NVIDIA's container toolkit with the
  `graphics` capability. The default is only `utility,compute`, so `nvidia-smi` works while Vulkan finds nothing. Setting
  `NVIDIA_DRIVER_CAPABILITIES` replaces the default, so list every one needed: `graphics,utility,compute,video`.
- **SSH.** These commands need no screen. If the card works at the desk but not over SSH, check item 4: a desktop login
  can be given device access that a remote login is not.
- **Virtual machine.** It has a real card only if one is passed through. Otherwise the outcome is "no card" for this
  machine, even if the host has one. Say it that way.
- **WSL2.** The bridge driver to the Windows card is hidden by default.
  `WGPU_ALLOW_UNDERLYING_NONCOMPLIANT_ADAPTER=1` lets 3D see it. The official docs warn that such drivers may have missing
  or broken features, so look at the picture with extra care.

## Fix a card that is not used: Windows

1. Install the card maker's current driver. `Microsoft Basic Display Adapter` in the system list means none is installed.
2. Bloodshot prefers Vulkan. If `vulkaninfo --summary` is available (it comes with the Vulkan SDK), read it as on Linux.
   On Windows the loader finds drivers through the registry, which the driver's installer writes: reinstall the driver
   rather than editing the registry.
3. `compiler=fxc` means Direct3D 12 was used with its old shader compiler, which cannot build the 3D renderer. Check
   item 4, then Vulkan. Otherwise Bloodshot needs `dxcompiler.dll` in an absolute `PATH` folder, beside the film
   program, or in the system folder.
4. `BLOODSHOT_WGPU_BACKEND` should be unset. To test one route, set it to `vulkan` or `d3d12` and read the error.
5. A Remote Desktop session or virtual machine may offer only a software adapter. Draw again at the computer itself.

## What to tell the person when it stays on the processor

With no card: "This computer has no graphics card, so films are drawn on the processor and take longer." There is nothing
to fix. Record the outcome "On the processor, no card" in the setup report, and do not raise it again.

With a card that is not used: "Your computer has a <card>, but Bloodshot is drawing on the processor because <cause>. The pictures are still made, but
films will render slowly until this is fixed. The next step is <step>." Give no figure for how much slower unless you
measured it.
