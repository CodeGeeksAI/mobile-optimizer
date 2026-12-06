"""Run adb and talk to one attached Android device."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass

from mobopt.errors import OptimizerError

DEFAULT_TIMEOUT_SECONDS = 300
READY_STATE = "device"
STATE_HINTS = {
    "unauthorized": "unlock the phone and accept the 'Allow USB debugging?' prompt",
    "offline": "unplug and plug the cable again, then unlock the phone",
    "no permissions": "on Linux, add the udev rules for adb or run 'adb kill-server' and retry",
}


class AdbError(OptimizerError):
    """adb is missing, the device is not usable, or a command failed."""


@dataclass(frozen=True)
class AttachedDevice:
    serial: str
    state: str


def run_adb(
    arguments: list[str], timeout: int = DEFAULT_TIMEOUT_SECONDS, check: bool = True
) -> str:
    executable = shutil.which("adb")
    if executable is None:
        raise AdbError(
            "adb not found on PATH; install Android platform-tools (see the README)"
        )
    try:
        result = subprocess.run(
            [executable, *arguments],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AdbError(f"adb timed out after {timeout}s: {arguments}") from exc
    if check and result.returncode != 0:
        reason = result.stderr.strip() or result.stdout.strip()
        raise AdbError(f"adb failed ({reason}): {arguments}")
    return result.stdout.replace("\r\n", "\n")


def attached_devices() -> list[AttachedDevice]:
    lines = run_adb(["devices"]).splitlines()[1:]
    pairs = (line.split("\t", 1) for line in lines if "\t" in line)
    return [AttachedDevice(serial, state.strip()) for serial, state in pairs]


def state_hint(state: str) -> str:
    return STATE_HINTS.get(state, "check the cable and the USB debugging setting")


def select_device(serial: str | None) -> Device:
    """Return the one usable device, or explain why there is none."""
    attached = attached_devices()
    if serial is not None:
        attached = [device for device in attached if device.serial == serial]
    if not attached:
        wanted = f"device {serial}" if serial else "no device"
        raise AdbError(
            f"{wanted} attached; connect the phone by USB and turn on USB debugging"
        )
    if len(attached) > 1:
        serials = ", ".join(device.serial for device in attached)
        raise AdbError(
            f"several devices attached; pass --serial with one of: {serials}"
        )
    chosen = attached[0]
    if chosen.state != READY_STATE:
        raise AdbError(
            f"device {chosen.serial} is '{chosen.state}': {state_hint(chosen.state)}"
        )
    return Device(chosen.serial)


def require_usb(serial: str) -> None:
    """Verify ADB can address the selected device through USB."""
    hint = "connect only the selected phone by USB and authorize this computer"
    if serial in ("", ".", ".."):
        raise AdbError("the selected phone returned an invalid serial")
    try:
        usb_serial = run_adb(["-d", "get-serialno"], timeout=10).strip()
    except AdbError as exc:
        raise AdbError(hint) from exc
    if usb_serial != serial or usb_serial == "unknown":
        raise AdbError(hint)


class Device:
    """One Android device addressed by serial number."""

    def __init__(self, serial: str) -> None:
        self.serial = serial

    def shell(
        self,
        command: str,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
        tolerate_failure: bool = False,
    ) -> str:
        """Run a command in the phone shell and return what it printed.

        `tolerate_failure` keeps the output of commands that report a partial
        failure, such as `find` meeting a folder it may not read.
        """
        return run_adb(
            ["-s", self.serial, "shell", command],
            timeout=timeout,
            check=not tolerate_failure,
        )

    def pull(self, phone_path: str, local_path: str, timeout: int) -> None:
        run_adb(["-s", self.serial, "pull", phone_path, local_path], timeout=timeout)
