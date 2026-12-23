"""A phone that lives in memory, standing in for a device behind adb."""

from __future__ import annotations

import hashlib
import shlex
import struct
import zlib
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
MODIFIED = 1700000000  # 2023-11-14
DF_OUTPUT = (
    "Filesystem     1K-blocks      Used Available Use% Mounted on\n"
    "/dev/block/dm-9 235730924 106339788 129391136  46% /data\n"
)


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


PREVIEW_PHOTO = "/sdcard/DCIM/Sample.png"


def preview_png(serial):
    def chunk(kind, data):
        content = kind + data
        return (
            struct.pack(">I", len(data))
            + content
            + struct.pack(">I", zlib.crc32(content))
        )

    rgb = b"\xfb\x25\x26" if serial == "FAKE123" else b"\x10\x8c\xeb"
    return b"".join(
        (
            b"\x89PNG\r\n\x1a\n",
            chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)),
            chunk(b"IDAT", zlib.compress(b"\0" + rgb)),
            chunk(b"IEND", b""),
        )
    )


class FakePhone:
    """Implements the two methods the tool calls on a device: shell and pull.

    `files` maps a phone path to its content. `outputs` maps the start of a
    shell command to what it prints. A command nobody planned for fails the
    test, so a test also proves which commands were not sent.
    """

    serial = "FAKE123"

    def __init__(self, files=None, outputs=None):
        self.files = dict(files or {})
        self.outputs = {
            "df -k /data": DF_OUTPUT,
            "dumpsys diskstats": fixture("diskstats.txt"),
            **(outputs or {}),
        }
        self.commands = []
        self.undeletable = set()
        self.removed_folders = set()
        self.corrupt_on_pull = set()

    def shell(self, command, timeout=0, tolerate_failure=False):
        self.commands.append(command)
        if command.startswith("check_temp()"):
            path = shlex.split(
                command.split("hash=$(sha256sum < ", 1)[1].split(") || exit 1\n", 1)[0]
            )[0]
            if path not in self.files:
                return "missing"
            identity = f"{len(self.files[path])}:{MODIFIED}:2:44:{MODIFIED}"
            return f"{identity}\n{self._sha256(path).split()[0]}\n{identity}"
        if command.startswith("technical_item()"):
            return self._technical(command)
        if command.startswith("if [ ! -L ") and "then echo removed" in command:
            path = shlex.split(command.split("&& rm -f ")[1].split(" && [ ! -e")[0])[0]
            if path not in self.files:
                return "refused"
            identity = f"{len(self.files[path])}:{MODIFIED}:2:44:{MODIFIED}"
            digest = hashlib.sha256(self.files[path]).hexdigest()
            if f'= "{identity}"' not in command or f'= "{digest}"' not in command:
                return "refused"
            return "refused" if self._remove([path]) else "removed"
        if command.startswith("if [ ! -L ") and "stat -c '%s:%Y:%d:%i:%Z'" in command:
            rows = []
            for line in command.split("\n"):
                operand = line.split("; then stat -c ")[1].split("; elif")[0]
                path = shlex.split(operand)[1]
                if path in self.files:
                    rows.append(f"{len(self.files[path])}:{MODIFIED}:2:44:{MODIFIED}")
                else:
                    rows.append("missing")
            return "\n".join(rows)
        words = shlex.split(command.split(";")[0])
        if words[:1] == ["find"] and "-type" in words and "f" in words:
            listing = self._list(words[1])
            return listing + "\nfind exit 0\n" if "find exit %s" in command else listing
        if words[:1] == ["sha256sum"]:
            return self._sha256(words[1])
        if words[:2] == ["rm", "-f"]:
            return self._remove(words[2:])
        if words[:1] == ["rmdir"]:
            return self._remove(words[1:])
        for start, output in self.outputs.items():
            if command.startswith(start):
                return output
        raise AssertionError(f"unexpected phone command: {command}")

    def pull(self, phone_path, local_path, timeout):
        content = self.files[phone_path]
        if phone_path in self.corrupt_on_pull:
            content = content[:-1] + b"?"
        Path(local_path).write_bytes(content)

    def sent(self, start: str) -> list[str]:
        return [command for command in self.commands if command.startswith(start)]

    def _list(self, root):
        return "".join(
            f"{len(content)}\t{MODIFIED}\t{path}\n"
            for path, content in self.files.items()
            if path.startswith(root)
        )

    def _sha256(self, path):
        if path not in self.files:
            return ""
        return f"{hashlib.sha256(self.files[path]).hexdigest()}  {path}\n"

    def _technical(self, command):
        rows = []
        folders = 'find "$name"' in command
        for line in command.splitlines():
            if not line.startswith("technical_item "):
                continue
            fields = shlex.split(line)
            path = fields[1]
            current = "unavailable"
            if folders:
                occupied = any(name.startswith(path + "/") for name in self.files)
                if not occupied and path not in self.removed_folders:
                    current = f"4096:{MODIFIED}:2:44:{MODIFIED}:"
            elif path in self.files:
                data = self.files[path]
                digest = hashlib.sha256(data).hexdigest()
                current = f"{len(data)}:{MODIFIED}:2:44:{MODIFIED}:{digest}"
            if fields[2] == "||":
                rows.append(current)
            elif path in self.undeletable or current != fields[2]:
                rows.append("refused")
            else:
                if folders:
                    self.removed_folders.add(path)
                else:
                    del self.files[path]
                rows.append("removed")
        return "\n".join(rows)

    def _remove(self, paths):
        for path in paths:
            if path not in self.undeletable:
                self.files.pop(path, None)
        return "".join(f"{path}\n" for path in paths if path in self.files)


def app_outputs(package, name="Messenger"):
    return {
        f"dumpsys package {package}": fixture("security-package.txt")
        .replace("net.example.clock", package)
        .replace("Clock", name),
        f"pm path --user 0 {package}": f"package:/data/app/{package}/base.apk",
        "pm list packages --user 0": "package:android",
        "pm list packages -s -u --user 0": f"package:android\npackage:{package}",
    }


def inventory_phone():
    return FakePhone(
        outputs={
            **app_outputs("com.example.chat"),
            "pm clear --user 0 com.example.chat": "Success",
            "pm uninstall --user 0 --versionCode 41 com.example.chat": "Success",
            "am get-current-user": "0",
            "pm list packages -3 -i --user 0": (
                "package:com.example.chat installer=null\n"
                "package:com.example.news installer=null\n"
                "package:com.example.old installer=null\n"
            ),
            "pm list packages -s -i --user 0": (
                "package:de.axelspringer.yana.zeropage installer=null\n"
                "package:com.samsung.android.app.tips installer=null\n"
                "package:com.sec.android.easyMover installer=null\n"
                "package:com.android.systemui installer=null\n"
            ),
            "dumpsys package packages": fixture("app-packages.txt"),
            "dumpsys usagestats": (
                'user=0\npackage=com.example.chat time=1 lastTimeUsed="2026-09-30 10:00:00"\n'
                'package=com.example.old time=1 lastTimeUsed="2026-09-30 10:00:01"\n'
                'user=10\npackage=com.example.chat time=1 lastTimeUsed="2026-11-29 09:00:00"\n'
            ),
            "date": "2026-11-29 10:00:00",
            "getprop": "samsung",
            "settings get secure": "com.custom.keyboard/.Keyboard",
            "cmd package resolve-activity": "com.custom.home/.Launcher",
        }
    )
