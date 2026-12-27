# adbdboot

A 9 KB Android app with one job: at boot, set the global setting
`adb_wifi_enabled` to 1 so the device's own `adbd` starts.

That setting is normalised by `Settings.Global`, and only two things can write
it without root:

| route | permission needed | usable by |
|---|---|---|
| `Settings.Global.putInt(...)` from an app process | `WRITE_SECURE_SETTINGS` | any app after one `pm grant` |
| `settings put global ...` (CLI) | `WRITE_SECURE_SETTINGS` **and** `INTERACT_ACROSS_USERS` (signature) | shell/root only |
| ContentProvider "external" route | `ACCESS_CONTENT_PROVIDERS_EXTERNALLY` (signature) | never |

That is why this is an app and not a shell script: the Settings API is the only
door a normal uid can open.

## Source

- `AndroidManifest.xml` — one `BOOT_COMPLETED` / `LOCKED_BOOT_COMPLETED` /
  `QUICKBOOT_POWERON` receiver
- `src/com/gta9pksu/adbdboot/BootReceiver.java` — the whole app
- `dev-keystore.jks` — development signing key (password: `ksuchain`), so you
  can rebuild and re-sign identically

## Build without Gradle

```sh
AJAR=$ANDROID_SDK/platforms/android-36/android.jar
BT=$ANDROID_SDK/build-tools/36.0.0

mkdir -p build/classes build/dex
javac -source 8 -target 8 -classpath "$AJAR" -d build/classes \
      src/com/gta9pksu/adbdboot/BootReceiver.java
"$BT/d8" --lib "$AJAR" --output build/dex \
      build/classes/com/gta9pksu/adbdboot/BootReceiver.class

"$BT/aapt2" link -o build/base.apk -I "$AJAR" \
      --manifest AndroidManifest.xml \
      --min-sdk-version 24 --target-sdk-version 34
# add classes.dex into base.apk (zip -j, or python zipfile)

"$BT/zipalign" -f 4 build/base.apk build/aligned.apk
"$BT/apksigner" sign --ks dev-keystore.jks --ks-pass pass:ksuchain \
      --key-pass pass:ksuchain --out adbdboot.apk build/aligned.apk
```

The `--min-sdk-version` flag is not optional: without it the package declares
target SDK 0 and `adb install` refuses with
`INSTALL_FAILED_DEPRECATED_SDK_VERSION`.

## Install

```sh
adb install -r adbdboot.apk
adb shell pm grant com.gta9pksu.adbdboot android.permission.WRITE_SECURE_SETTINGS
```

## Test without rebooting

The receiver is explicit, so you can fire it by hand:

```sh
adb shell su -c 'settings put global adb_wifi_enabled 0'
adb shell su -c 'am broadcast -n com.gta9pksu.adbdboot/.BootReceiver'
adb shell su -c 'settings get global adb_wifi_enabled'   # -> 1
adb shell getprop init.svc.adbd                          # -> running
```

Note that `settings put ...` needs root: as a plain app uid the CLI hits the
`INTERACT_ACROSS_USERS` wall described above.
