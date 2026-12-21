"""Install the verified Google Platform-Tools package for the current Mac user."""

from __future__ import annotations

import hashlib
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from mobopt.android.adb import find_adb, platform_tools_directory
from mobopt.errors import OptimizerError
from mobopt.render import Report

VERSION = "37.0.3"
DOWNLOAD_URL = (
    f"https://dl.google.com/android/repository/platform-tools_r{VERSION}-darwin.zip"
)
LICENSE_URL = "https://developer.android.com/studio/terms"
# macOS cask digest published alongside this exact version and Google URL:
# https://formulae.brew.sh/api/cask/android-platform-tools.json
SHA256 = "df21339b9371fef9b19264404338dc686f59a88a1dce634b963da344909001d6"


class SetupError(OptimizerError):
    def __init__(self, status: str, message: str):
        super().__init__(message)
        self.status = status


def setup_adb(confirm: bool) -> Report:
    report = Report("ADB setup", data={"status": "available"})
    if find_adb():
        report.notes.append("ADB is already available. Run doctor to check the phone.")
        return report
    if sys.platform != "darwin":
        raise SetupError(
            "unsupported_platform", "install Android Platform-Tools using the README"
        )
    destination = platform_tools_directory()
    report.data.update(
        version=VERSION, destination=str(destination), license_url=LICENSE_URL
    )
    if not confirm:
        report.data["status"] = "confirmation_required"
        report.notes.extend(
            [
                f"Download Google SDK Platform-Tools {VERSION} for Mac to {destination}.",
                f"Read the Android SDK License Agreement at {LICENSE_URL}.",
                "If you agree to the terms, rerun setup adb --confirm to install locally.",
            ]
        )
        return report
    if install(destination):
        report.data["status"] = "installed"
        report.notes.append("Platform-Tools installed. Run doctor to check the phone.")
    else:
        report.notes.append("ADB is already available. Run doctor to check the phone.")
    return report


def install(destination: Path) -> bool:
    # The lock also covers independent GUI windows and standalone CLI invocations.
    import fcntl

    try:
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (destination.parent / ".adb-setup.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise SetupError(
                    "busy", "another ADB installation is running; wait and retry"
                ) from exc
            if find_adb():
                return False
            with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
                staging = Path(temp)
                archive = staging / "platform-tools.zip"
                download(archive)
                if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
                    raise SetupError(
                        "invalid_archive", "download did not match the verified archive"
                    )
                unpack(archive, staging)
                (staging / "platform-tools").rename(destination)
                return True
    except OSError as exc:
        raise SetupError(
            "local_error",
            "cannot install Platform-Tools in the Mobile Optimizer folder",
        ) from exc


def download(archive: Path) -> None:
    try:
        subprocess.run(
            [
                "/usr/bin/curl",
                "-q",
                "--fail",
                "--silent",
                "--show-error",
                "--proto",
                "=https",
                "--connect-timeout",
                "15",
                "--max-time",
                "90",
                "--max-filesize",
                str(64 * 1024 * 1024),
                "--output",
                str(archive),
                DOWNLOAD_URL,
            ],
            check=True,
            capture_output=True,
            timeout=95,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise SetupError(
            "download_failed",
            "cannot download from Google; check the network and retry",
        ) from exc


def unpack(archive: Path, staging: Path) -> None:
    try:
        with zipfile.ZipFile(archive) as package:
            for member in package.infolist():
                path = PurePosixPath(member.filename)
                mode = member.external_attr >> 16
                if (
                    path.is_absolute()
                    or not path.parts
                    or path.parts[0] != "platform-tools"
                    or ".." in path.parts
                    or stat.S_ISLNK(mode)
                ):
                    raise zipfile.BadZipFile("unexpected archive entry")
                target = staging.joinpath(*path.parts)
                if member.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with package.open(member) as source, target.open("xb") as output:
                        shutil.copyfileobj(source, output)
                    target.chmod(0o700 if mode & 0o111 else 0o600)
        adb = staging / "platform-tools" / "adb"
        if not shutil.which(str(adb)):
            raise zipfile.BadZipFile("ADB executable missing")
    except zipfile.BadZipFile as exc:
        raise SetupError("invalid_archive", "invalid Platform-Tools archive") from exc
