# Setup: adb and USB debugging

Use these steps when `doctor` reports that adb is missing or that no phone is ready. Give the user one step at a time and run `doctor` again after each change.

## 1. Install adb on the computer

adb (Android Debug Bridge) is Google's official command line tool for talking to an Android device over USB. It ships in the "Android SDK Platform-Tools" package.

When ADB is missing on macOS, offer the built-in `setup adb` preview.
Show the version, installation directory and Google license URL. The owner
must review and explicitly accept the terms and installation before you
run `setup adb --confirm`. After cancellation keep the manual option and
retry available. Use `doctor` to verify this private installation. It does
not add `adb` to the shell’s search path.

For a system-wide installation, use the appropriate package manager.

| System | Command |
| --- | --- |
| macOS with Homebrew | `brew install --cask android-platform-tools` |
| Debian, Ubuntu | `sudo apt install adb` |
| Fedora | `sudo dnf install android-tools` |
| Arch | `sudo pacman -S android-tools` |
| Windows | `winget install Google.PlatformTools` |

Without a package manager: download "SDK Platform-Tools" from <https://developer.android.com/tools/releases/platform-tools>, unzip it, and add the folder to `PATH`.

Check with `adb version`. The tool also needs Python 3.10 or later (`python3 --version`).

## 2. Turn on Developer options on the phone

1. Open **Settings > About phone**.
2. Find **Build number**. On Samsung it is under **Software information**; on Xiaomi tap **OS version** (or **MIUI version**) instead.
3. Tap it seven times. The phone asks for the PIN, then shows "You are now a developer".

## 3. Turn on USB debugging

1. Open **Settings > Developer options** (on some phones under **Settings > System**).
2. Turn on **USB debugging** and accept the warning.
3. Samsung with **Auto Blocker** on: USB debugging is blocked. Turn Auto Blocker off in **Settings > Security and privacy > Auto Blocker**, then repeat step 2.

## 4. Connect and authorize

1. Plug the phone into the computer with a data cable. Charge-only cables do not work.
2. Unlock the phone. It shows **Allow USB debugging?** with the computer's key fingerprint.
3. Tick **Always allow from this computer** and tap **Allow**.
4. Run `doctor`: the phone must be listed with state `device`.

## What each state means

| State | Meaning | Fix |
| --- | --- | --- |
| no device listed | the phone is not seen | another cable or port; USB debugging on; phone unlocked |
| `unauthorized` | the prompt was not accepted | unlock the phone and accept it; if no prompt appears, **Developer options > Revoke USB debugging authorizations**, then plug again |
| `offline` | the connection is stale | unplug and plug again; `adb kill-server` |
| `no permissions` (Linux) | udev rules are missing | install the distribution's Android udev rules (Debian, Ubuntu: `android-sdk-platform-tools-common`; Arch: `android-udev`) and plug again |

## When the work is done

USB debugging gives a trusted computer broad control of the phone. Tell the user to turn it off again in **Developer options** when they finish, unless they use it regularly.
