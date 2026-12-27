# gta9p-ksu

Loads KernelSU on a Samsung device after every reboot — entirely on the device
itself. No PC, no external server, no paid apps, no bootloader unlock, no
flashing.

```
Target : Galaxy Tab A9+ 5G (SM-X216B / gta9p), X216BXXUDEZGF, EUX
SoC    : Qualcomm Snapdragon 695 (SM6375, board "blair")
One UI : 8.0 (Android 16, ro.build.version.oneui=80000)
Kernel : 6.1.172-android14-11-32532371-abX216BXXUDEZGF
Chain  : CVE-2026-98260  ->  KernelSU v3.4.2 as an LKM (late load)
Manager: KernelSU-Next v3.4.2 (33355), package com.rifsxd.ksunext
```

> [!WARNING]
> This exploits an unpatched kernel bug. It stops working the moment Samsung
> ships a firmware with the fix, and the offsets here are specific to the build
> above. They are also specific to the SoC: this is the Snapdragon 695 (SM6375,
> board "blair"), while the plain Tab A9 (SM-X110/X115) runs a MediaTek Helio
> G99 and Exynos-based Samsungs are a third platform again. The payload and the
> module are built per SoC and per kernel build, so neither carries over —
> another model will not work. Nothing is flashed or unlocked, but rooting may
> void the warranty, might trip Knox and may break banking or streaming apps.

## 1. How it works

1. At boot, [`adbdboot`](adbdboot) sets the global setting `adb_wifi_enabled`
   to 1, which starts the device's own `adbd`.
2. `Termux:Boot` runs `~/.termux/boot/termux-services`, which starts
   `~/gta9p-ksu/gta9p-ksu.sh`.
3. The chain connects Termux' own `adb` client to `127.0.0.1:5555`. That lands
   in the SELinux domain `u:r:shell:s0`, the only unprivileged domain allowed
   to read tracefs.
4. `umh-root` (CVE-2026-98260) runs inside that domain, switches SELinux to
   permissive and starts a root daemon on `127.0.0.1:4545` (loopback only, one
   connection per start).
5. Through that daemon `/proc/kallsyms` is dumped, `kernelsu.ko` is patched with
   this boot's addresses and loaded with `insmod`.
6. SELinux goes back to enforcing. `su` works from then on.

## 2. Repository layout

| file | role |
|---|---|
| `gta9p-ksu.sh` | the entry point; everything above |
| `umh-root` | the exploit payload (copied to `/data/local/tmp`, shell domain only) |
| `umh-root-src/` | its source (`timer.c`, `offsets.h`, `BUILD.txt`); not needed to install |
| `kernelsu.ko` | KernelSU v3.4.2 with the Samsung DEFEX patch, unpatched |
| `patch-module.py` | writes this boot's kallsyms addresses into the module |
| `adbdboot-on` | helper: `su -c` the switch, then wait for `adbd` |
| `adbdboot/` | the 9 KB boot helper app, with source and its own README |

## 3. Requirements

- Termux from F-Droid with `android-tools` and `python3`
  (`pkg install android-tools python3`)
- [`adbdboot`](adbdboot) installed and granted `WRITE_SECURE_SETTINGS`
- Termux:Boot installed
- KernelSU manager app `com.rifsxd.ksunext` **v3.4.2** (versionCode 33355) —
  [KernelSU_Next_v3.4.2_33355-release.apk](https://github.com/KernelSU-Next/KernelSU-Next/releases/download/v3.4.2/KernelSU_Next_v3.4.2_33355-release.apk) or the
  [v3.4.2 release page](https://github.com/KernelSU-Next/KernelSU-Next/releases/tag/v3.4.2)
- An adb key authorised for `127.0.0.1:5555` (once, see 4.2.1, then 4.6.2)

## 4. Install

Five steps, in this order. Only 4.2 needs attention; the rest is copy-paste.

### 4.1 Put the files in place

```sh
tar xpf gta9p-ksu.tar -C ~
ls -l ~/gta9p-ksu
```

`-p` keeps the permissions that are in the tar.

### 4.2 The adb key

#### 4.2.1 First time

```sh
cd ~/gta9p-ksu
ssh-keygen -t rsa -b 2048 -m PEM -N "" -f adbkey
{ ssh-keygen -e -m PKCS8 -f adbkey.pub | grep -v -- "-----" | tr -d '\n'; echo " gta9p-ksu"; } > adbkey.line
ADB_VENDOR_KEYS=~/gta9p-ksu/adbkey adb connect 127.0.0.1:5555
```

A dialog appears on the device: *Allow USB debugging?* → tick **Always allow**
and accept. Then check:

```sh
ADB_VENDOR_KEYS=~/gta9p-ksu/adbkey adb shell id    # uid=2000(shell) ... u:r:shell:s0
```

The chain sets `ADB_VENDOR_KEYS` itself, so this is a one-time step. `adbkey` is
your private key — never share or commit it.

#### 4.2.2 If it errors instead

| message | fix |
|---|---|
| `error in libcrypto: unsupported` on `-e -m PKCS8` | the `.pub` is damaged; rebuild it: `ssh-keygen -y -f adbkey > adbkey.pub` |
| `failed to authenticate to 127.0.0.1:5555` | the key is not known yet: accept the dialog (4.2.1) or append it (4.6.2) |
| `connected`, then `device offline` | `adbd` is not running; check `getprop init.svc.adbd` and that the boot app has `WRITE_SECURE_SETTINGS` |

### 4.3 The boot helper app

```sh
adb install -r adbdboot/adbdboot.apk
adb shell pm grant com.gta9pksu.adbdboot android.permission.WRITE_SECURE_SETTINGS
```

### 4.4 Boot trigger

Copy-paste this once. It puts the chain line directly after `termux-wake-lock`
(adding that line if your file does not have it yet), leaves your other lines
alone, and running it twice changes nothing.

```sh
mkdir -p ~/.termux/boot
F=~/.termux/boot/termux-services
[ -f "$F" ] || printf '#!/data/data/com.termux/files/usr/bin/sh\ntermux-wake-lock\n' > "$F"
grep -qx 'termux-wake-lock' "$F" || printf 'termux-wake-lock\n' >> "$F"
sed -i '\|/gta9p-ksu\.sh|d' "$F"
sed -i '\|termux-wake-lock|a nohup "$HOME/gta9p-ksu/gta9p-ksu.sh" >/dev/null 2>&1 &' "$F"
chmod 700 "$F"
```

Check it:

```sh
cat ~/.termux/boot/termux-services
```

### 4.5 First run, by hand

```sh
~/gta9p-ksu/gta9p-ksu.sh
```

This run is what gives you root. Confirm it before going on:

```sh
su -c id    # uid=0(root) ... context=u:r:ksu:s0
```

### 4.6 Now that you have root — two one-time steps

#### 4.6.1 adbd on the fixed port 5555

Without this, wireless debugging hands `adbd` a random port each time it is
toggled, and the chain has to scan the whole range to find it. With it pinned,
the chain always finds `127.0.0.1:5555`, and from the PC the tablet is always at
`<tablet-ip>:5555`:

```sh
su -c 'setprop persist.adb.tcp.port 5555'
su -c 'getprop persist.adb.tcp.port'    # 5555
```

Takes effect at the next `adbd` start. The property only fixes the port — it does
not start `adbd` after a reboot; the boot helper app in 4.3 does that.

#### 4.6.2 Make the key permanent

Same key, but in the permanent list (`adb_keys`) instead of the temporary one,
so "Revoke USB debugging authorizations" cannot remove it.

```sh
su -c 'cat /data/data/com.termux/files/home/gta9p-ksu/adbkey.line >> /data/misc/adb/adb_keys'
su -c 'chmod 640 /data/misc/adb/adb_keys'
```

Takes effect at the next boot.

Then reboot. The chain does the rest. From the PC:

```sh
adb connect <tablet-ip>:5555
adb devices        # <tablet-ip>:5555   device
```

## 5. Verify

```sh
su -c id                          # uid=0(root) ... context=u:r:ksu:s0
/system/bin/getenforce            # Enforcing
grep -c kernelsu /proc/modules    # 1
tail -20 ~/gta9p-ksu/gta9p-ksu.log
```

## 6. Logs

One log for the whole chain: `/data/local/tmp/samtimer/gta9p-ksu.log`.
`~/gta9p-ksu/gta9p-ksu.log` is a symlink to it, so the run can be read from the
directory the script lives in — without root, because the runtime directory is
`0755` and the log `0644`.

```
14:17:04 start: adbd reachable
14:17:41 attempt 1: exploit started
14:17:44 root daemon listening after 2s (attempt 1)
14:17:45 module patched: resolved: 229, missing: 0
14:17:49 kernelsu loaded; su: uid=0(root) ... context=u:r:ksu:s0
14:17:50 selinux=Enforcing
```

## 7. Known limits

- The exploit depends on the KASLR layout. A single attempt sometimes fails, so
  the chain retries up to 3 times in one boot, and reboots itself (up to 3 boots)
  when those fail. A failed attempt breaks nothing.
- If the exploit parks instead of exiting, the chain reboots the device and tries
  again on the next boot (at most 3 boots, then it stops and says so in the log).
  A second exploit next to a parked one is what causes the kernel panic, so a
  reboot is the only safe retry. That is also how a failed run ends up with root
  anyway: nothing to do by hand.
- Never unload the module with `rmmod`; that panics. Reboot instead.
- Root lives in RAM only: a reboot means running the chain again, which is what
  4.4 automates.
- If the Termux data is wiped, the key and the chain are gone and a PC is needed
  once to set it up again.

## 8. Credits

- CVE-2026-98260 and the reference timer/UMH technique: the Root My Galaxy
  payload work and the public ports of the same bug.
- KernelSU / KernelSU-Next for the LKM and the manager app.
- Termux, for making all of this scriptable on the device itself.

## 9. License

MIT — see [LICENSE](LICENSE). Use it on hardware you own. Rooting may void the
warranty, might trip Knox and may break banking or streaming apps; that is your
call, not the authors'.
