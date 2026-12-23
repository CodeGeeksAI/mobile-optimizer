"""One reviewed file, created exclusively in its existing Android directory."""

from __future__ import annotations

import shlex
import subprocess
from pathlib import PurePosixPath

from mobopt import selection, trash
from mobopt.android import adb, browser, transfer


def _destination(path):
    selection.require(
        browser.public_path(path) and "\0" not in path and "\n" not in path,
        trash.INVALID,
    )
    root = browser.ROOT.match(path).group().rstrip("/")
    relative = PurePosixPath(path).relative_to(root)
    folder = "" if relative.parent == PurePosixPath(".") else "/" + str(relative.parent)
    # Pin the physical working directory before opening a single relative name.
    # /sdcard itself is a platform symlink. No link below it may redirect the write.
    return f"""root={shlex.quote(root)}
folder={shlex.quote(folder)}
file={shlex.quote("./" + relative.name)}
if ! {{ [ "$root" = /sdcard ] || [ ! -L "$root" ]; }} ||
   ! cd -P "$root" || ! base=$(pwd -P) || ! cd -P ".$folder" ||
   [ "$(pwd -P)" != "$base$folder" ] || [ ! -w . ]; then
    echo folder_unavailable
    exit 0
fi
if [ -e "$file" ] || [ -L "$file" ]; then
    echo collision
    exit 0
fi
"""


def check(device, record):
    selection.require(device.serial == record["serial"], trash.INVALID)
    command = _destination(record["item"]["path"])
    outcome = device.shell(command + "echo ready").strip()
    if outcome not in {"ready", "collision", "folder_unavailable"}:
        return "phone_unavailable"
    return outcome


def restore(device, record, snapshot):
    """Send only the privately staged verified bytes, never an adb push."""
    selection.require(device.serial == record["serial"], trash.INVALID)
    item = record["item"]
    # mksh noclobber protects a competing file created after the presence check.
    # A transport failure may leave a partial file. Never delete or retry over it.
    command = (
        _destination(item["path"])
        + """set -C &&
cat > "$file" &&
[ -f "$file" ] && [ ! -L "$file" ] &&
sha256sum < "$file"
"""
    )
    try:
        result = subprocess.run(
            [adb.adb_executable(), "-s", device.serial, "shell", "-T", command],
            stdin=snapshot,
            capture_output=True,
            timeout=transfer.TRANSFER_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired, adb.AdbError):
        return "unverified"
    if result.returncode:
        return "unverified"
    output = result.stdout.decode(errors="replace").strip()
    if output in {"folder_unavailable", "collision"}:
        return output
    if output.partition(" ")[0] != item["digest"]:
        return "unverified"
    return "restored"
