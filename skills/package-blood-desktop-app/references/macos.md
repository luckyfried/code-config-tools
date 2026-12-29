# macOS: an app in a disk image

Replace `My App`, `my-app` and `org.example.my-app` throughout. Run these on a Mac.

Contents: [which Mac](#1-which-mac) · [icon](#2-make-the-icon) · [app](#3-put-the-app-together) ·
[sign](#4-sign) · [pack](#5-pack) · [check](#6-check-the-copy-that-comes-out) ·
[what the person sees](#7-what-the-person-sees) · [notarize](#8-with-a-paid-developer-account)

## 1. Which Mac

| Mac | Build |
|---|---|
| Apple silicon | `blood build app.main -o build/my-app` on an Apple silicon Mac |
| Intel | `blood build app.main --target x86_64-apple-darwin -o build/my-app-intel` |
| Both in one file | build both, then `lipo -create -output build/my-app-both build/my-app build/my-app-intel` |

An Intel-only program needs Rosetta on Apple silicon. An Apple silicon program does not run on Intel at all. Blood only
cross-compiles for Intel and does not test it, so try it on an Intel Mac or say it is untried.

`lipo -archs <program>` must list exactly what you promise: `arm64`, `x86_64`, or both.

A build needs macOS 15.0 or newer. To reach a little further back, set `MACOSX_DEPLOYMENT_TARGET=14.4` on the build.
Blood ignores anything lower and keeps 15.0. Read the real value from the program:

```sh
vtool -show-build build/my-app
```

Use its `minos` for `LSMinimumSystemVersion` below. If they differ, someone gets a crash in place of a clear message.

The official `ui` package uses only libraries that come with macOS. Confirm it for this app:

```sh
otool -L build/my-app
```

Every path must start with `/System/Library/` or `/usr/lib/`. Copy anything else into `Contents/Frameworks` in step 3 and,
before signing, point the program at that copy. Do the same for a copied library that needs another one.

```sh
install_name_tool -change "<path otool printed>" "@loader_path/../Frameworks/<file name>" "stage/My App.app/Contents/MacOS/my-app"
```

## 2. Make the icon

Start from a square 1024 by 1024 PNG. Make a folder `AppIcon.iconset` with these files at these pixel sizes:

| File | Pixels | File | Pixels |
|---|---|---|---|
| `icon_16x16.png` | 16 | `icon_16x16@2x.png` | 32 |
| `icon_32x32.png` | 32 | `icon_32x32@2x.png` | 64 |
| `icon_128x128.png` | 128 | `icon_128x128@2x.png` | 256 |
| `icon_256x256.png` | 256 | `icon_256x256@2x.png` | 512 |
| `icon_512x512.png` | 512 | `icon_512x512@2x.png` | 1024 |

```sh
iconutil -c icns -o build/AppIcon.icns AppIcon.iconset
```

## 3. Put the app together

Start from an empty staging folder every time.

```text
stage/My App.app/
  Contents/
    Info.plist
    MacOS/my-app            the program, and nothing that is not code
    Resources/AppIcon.icns  the icon, fonts, pictures and other data
```

`Contents/Info.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleName</key><string>My App</string>
  <key>CFBundleDisplayName</key><string>My App</string>
  <key>CFBundleIdentifier</key><string>org.example.my-app</string>
  <key>CFBundleExecutable</key><string>my-app</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundleShortVersionString</key><string>1.0.0</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSMinimumSystemVersion</key><string>15.0.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
```

- `CFBundleExecutable` is the exact file name in `MacOS`, which must be executable (`chmod +x`).
- `CFBundleIconFile` names a file in `Resources`. A wrong name gives the generic icon and no error.
- `CFBundleIdentifier` may use letters, digits, `-` and `.` only. Choose it once and never change it.
- Raise `CFBundleVersion` for every package you send.
- `Info.plist` starts with a capital I.

Run `plutil -lint "stage/My App.app/Contents/Info.plist"`. It must say `OK`.

The `.app` folder is what stops the Terminal window. A bare program opened from Finder opens in Terminal.

## 4. Sign

Blood's linker already signs the bare program on this computer. That signature does not cover the icon, `Info.plist` or
the rest of the app, so sign again once the app is complete. Without a paid account, sign ad hoc with `-`:

```sh
xattr -cr "stage/My App.app"
codesign --force --sign - "stage/My App.app"
codesign --verify --deep --strict --verbose=2 "stage/My App.app"
```

- Sign last. Any later change to a file inside breaks the signature.
- Sign libraries in `Contents/Frameworks` first, one by one, then the app. Do not sign with `--deep`; it is for checking.
- "resource fork, Finder information, or similar detritus not allowed" means extra file attributes. The `xattr -cr` line
  removes them.

An ad-hoc signature shows that the app is unchanged. It does not say who made it, and it does not stop the first-open
warning.

## 5. Pack

A disk image is the usual choice. The person drags the app to Applications.

```sh
mkdir image
ditto "stage/My App.app" "image/My App.app"
ln -s /Applications image/Applications
hdiutil create -volname "My App" -srcfolder image -ov "My-App-1.0.0-macos-arm64.dmg"
```

The `hdiutil` manual for macOS 27 calls it deprecated in favor of `diskutil image`. If `hdiutil` is missing or warns, read
`man diskutil`.

For a zip, use `ditto`, which keeps links and attributes. Do not use a general zip tool:

```sh
ditto -c -k --keepParent "stage/My App.app" "My-App-1.0.0-macos-arm64.zip"
```

## 6. Check the copy that comes out

Checking the app in `stage` proves nothing about the file you send.

```sh
t=$(mktemp -d)
mkdir "$t/mount" "$t/out"
hdiutil attach -readonly -nobrowse -mountpoint "$t/mount" "My-App-1.0.0-macos-arm64.dmg"
ditto "$t/mount/My App.app" "$t/out/My App.app"
hdiutil detach "$t/mount"
codesign --verify --deep --strict --verbose=2 "$t/out/My App.app"
HOME="$t" "$t/out/My App.app/Contents/MacOS/my-app" --headless-render "$t/shot.png" --frames 20
```

For a zip, replace the three `hdiutil` and `ditto` lines with `ditto -x -k "My-App-1.0.0-macos-arm64.zip" "$t/out"`.

Pass:

- `codesign` ends with exit code 0 and says `valid on disk`.
- The picture shows the app.
- `open "$t/out/My App.app"`, then a double-click in Finder: the app's own name in the menu bar and Dock, its own icon,
  and no Terminal window. A person or a screenshot has to confirm this.

If the signature fails here but passed in `stage`, the packing step changed the app. Do not sign the unpacked copy to make
the check pass.

A file made on this Mac opens without the warning others get. To see what they see, download the finished file through a
browser, copy the app to Applications, and open it there.

## 7. What the person sees

An app that is not notarized is stopped the first time. macOS says it cannot verify that the app is free of malware. It
does this with a valid ad-hoc signature too. Say so plainly. Steps for the note:

1. Open the disk image and drag the app to Applications. If the version there saved its data inside or beside the app,
   quit it, copy that data into the data folder, and drag the new app to the Desktop instead. Move it to Applications
   only after it shows the data.
2. Open the app once. When the warning appears, press **Done**, not **Move to Trash**.
3. Open **System Settings**, then **Privacy & Security**, and scroll down to **Security**.
4. Press **Open Anyway**. The button is there for about an hour after the attempt.
5. Confirm, and enter the login password if asked.

After that a double-click works. A new version may ask again. Since macOS 15, Control-clicking the app no longer skips the
warning, so do not give that older advice. A work computer may block the app entirely.

If you saw the warning yourself, copy its exact words into the note. The wording changes between macOS versions.

## 8. With a paid developer account

Notarization removes that block. It needs an Apple Developer Program membership (99 USD a year when this was written) and
a **Developer ID Application** certificate, which the account holder creates. An ad-hoc signature cannot be notarized.

The person must run the credential step themselves. Never ask for the password or put it in a file.

```sh
xcrun notarytool store-credentials "my-notary-profile" --apple-id "<Apple ID>" --team-id "<team id>"
```

Then, with the app complete in `stage`:

```sh
codesign --force --options runtime --timestamp --sign "Developer ID Application: <name> (<team id>)" "stage/My App.app"
codesign --verify --deep --strict --verbose=2 "stage/My App.app"
```

Make the disk image as in step 5, then:

```sh
codesign --sign "Developer ID Application: <name> (<team id>)" --timestamp -i org.example.my-app.dmg "My-App-1.0.0-macos-arm64.dmg"
xcrun notarytool submit "My-App-1.0.0-macos-arm64.dmg" --keychain-profile "my-notary-profile" --wait
xcrun stapler staple "My-App-1.0.0-macos-arm64.dmg"
```

- `submit` uploads the app to Apple. Get the person's yes first.
- If the result is not `Accepted`, read `xcrun notarytool log <submission id> --keychain-profile "my-notary-profile"`.
- `--options runtime` turns on the hardened runtime, which can stop some code from working. Repeat every check in step 6.
- A zip cannot be stapled. Submit it, staple the `.app`, and make a new zip.
- `spctl -a -t exec -vv "$t/out/My App.app"` must say `accepted`.
