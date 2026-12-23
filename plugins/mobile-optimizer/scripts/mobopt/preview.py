"""Read one current public file from an exact, phone-bound inventory record."""

from __future__ import annotations

import base64
import json
import shlex
import subprocess
import sys
import threading
from pathlib import PurePosixPath

from mobopt import selection
from mobopt.android.adb import AdbError, adb_executable, select_device
from mobopt.android.transfer import metadata
from mobopt.render import Report

LIMITS = {"photo": 16 * 1024**2, "pdf": 16 * 1024**2, "media": 48 * 1024**2}
EXTENSIONS = {
    "photo": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "pdf": {".pdf"},
    "media": {
        ".mp4",
        ".m4v",
        ".mov",
        ".webm",
        ".mp3",
        ".m4a",
        ".wav",
        ".ogg",
        ".opus",
        ".flac",
    },
}
TIMEOUT = 40


def photo_mime(data):
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def format_mime(kind, extension, data):
    if kind == "photo":
        return photo_mime(data)
    if kind == "pdf":
        return "application/pdf" if data.startswith(b"%PDF-") else None
    if extension in {".mp4", ".m4v", ".mov", ".m4a"} and data[4:8] == b"ftyp":
        return {".m4a": "audio/mp4", ".mov": "video/quicktime"}.get(
            extension, "video/mp4"
        )
    if extension == ".webm" and data.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    if extension == ".wav" and data.startswith(b"RIFF") and data[8:12] == b"WAVE":
        return "audio/wav"
    if extension == ".mp3" and (
        data.startswith(b"ID3")
        or (len(data) >= 2 and data[0] == 255 and data[1] & 224 == 224)
    ):
        return "audio/mpeg"
    if extension in {".ogg", ".opus"} and data.startswith(b"OggS"):
        return "audio/ogg"
    if extension == ".flac" and data.startswith(b"fLaC"):
        return "audio/flac"
    return None


def read_bytes(device, path, byte_limit):
    # exec-out keeps payload bytes unchanged. The fixed bound also limits a
    # device-side file replacement while the command is reading.
    with subprocess.Popen(
        [
            adb_executable(),
            "-s",
            device.serial,
            "exec-out",
            f"head -c {byte_limit} {shlex.quote(path)}",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as process:
        try:
            data, _ = process.communicate(timeout=TIMEOUT)
        finally:
            if process.poll() is None:
                process.kill()
        if process.returncode:
            raise AdbError("preview read failed")
        return data


def observed(value):
    fields = value.split(":")
    if len(fields) == 5 and all(field.isdecimal() for field in fields):
        return int(fields[0]), int(fields[1])
    return None


def load(serial, file, kind):
    extension = PurePosixPath(file["path"]).suffix.lower()
    if not isinstance(kind, str) or extension not in EXTENSIONS.get(kind, set()):
        return dict(status="unsupported")
    if file["size"] > LIMITS[kind]:
        return dict(status="too_large")
    try:
        device = select_device(serial)
        before = metadata(device, file["path"])
        if observed(before) != (file["size"], file["modified"]):
            return dict(status="unavailable" if before == "missing" else "changed")
        data = read_bytes(device, file["path"], file["size"] + 1)
        if len(data) != file["size"] or metadata(device, file["path"]) != before:
            return dict(status="changed")
    except (AdbError, OSError, subprocess.SubprocessError):
        return dict(status="unavailable")
    mime = format_mime(kind, extension, data)
    if mime is None:
        return dict(status="unsupported")
    return dict(
        status="ready", mime=mime, content=base64.b64encode(data).decode("ascii")
    )


def arguments(steps):
    parser = steps.add_parser(
        "preview", help="read one exact file for local preview from JSON on stdin"
    )
    parser.add_argument(
        "--cancel-on-eof", action="store_true", help="cancel the read when stdin closes"
    )


def report(args, cancel_on_eof):
    try:
        request = (
            json.loads(sys.stdin.readline())
            if args.cancel_on_eof
            else json.load(sys.stdin)
        )
        serial = request["serial"]
        selection.require(isinstance(serial, str) and serial and "\0" not in serial)
        selection.require(args.serial is None or serial == args.serial)
        files = selection.exact_files(serial, [request["file"]])
        identity, file = next(iter(files.items()))
    except (TypeError, KeyError, ValueError):
        selection.require(
            False,
            "provide an exact file from this phone's scan as JSON on standard input",
        )
    try:
        if args.cancel_on_eof:
            threading.Thread(target=cancel_on_eof, daemon=True).start()
        result = load(serial, file, request.get("kind", "photo"))
    except KeyboardInterrupt:
        result = dict(status="cancelled")
    data = dict(serial=serial, id=identity, **result)
    return Report(
        "Local file preview", data=data, notes=[f"Preview: {result['status']}."]
    )
