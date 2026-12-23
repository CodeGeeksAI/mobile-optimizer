"""Exercise setup using a local archive and an invented ADB executable."""

import hashlib
import json
import shutil
import sys
import zipfile

import pytest
from mobopt.android import setup
from mobopt.android.adb import Device, find_adb
from mobopt.android.browser import scan_lines
from mobopt.cli import main

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS setup flow")


def test_preview_install_and_discovery(monkeypatch, optimizer_home, tmp_path, capsys):
    monkeypatch.setenv("PATH", str(tmp_path))
    archive = tmp_path / "source.zip"
    adb = zipfile.ZipInfo("platform-tools/adb")
    adb.external_attr = 0o100755 << 16
    with zipfile.ZipFile(archive, "w") as package:
        package.writestr(
            adb,
            """#!/bin/sh
case "$1" in
version) echo 'Android Debug Bridge version 1.0.41';;
devices) echo 'List of devices attached';;
-s) echo 'done:0:/sdcard/';;
esac
""",
        )
    monkeypatch.setattr(
        setup, "SHA256", hashlib.sha256(archive.read_bytes()).hexdigest()
    )
    requests = []

    def download(destination):
        requests.append(destination)
        shutil.copyfile(archive, destination)
        # A concurrent retry during installation must never start another download.
        with pytest.raises(setup.SetupError, match="installation is running"):
            setup.setup_adb(True)

    monkeypatch.setattr(setup, "download", download)

    def cli(*args):
        assert main(["--json", *args]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    preview = cli("setup", "adb")
    assert preview["status"] == "confirmation_required"
    assert preview["license_url"] == setup.LICENSE_URL
    assert not optimizer_home.exists()
    assert requests == []
    installed = cli("setup", "adb", "--confirm")
    assert installed["status"] == "installed"
    assert find_adb() == str(optimizer_home / "platform-tools" / "adb")
    assert cli("doctor")["status"] == "no_device"
    assert list(scan_lines(Device("FAKE123"))) == ["done:0:/sdcard/"]
    assert cli("setup", "adb", "--confirm")["status"] == "available"
    assert len(requests) == 1
    assert not requests[0].exists()


def test_corrupt_download_leaves_no_executable(
    monkeypatch, optimizer_home, tmp_path, capsys
):
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(
        setup, "download", lambda archive: archive.write_bytes(b"corrupt")
    )
    assert main(["--json", "setup", "adb", "--confirm"]) == 2
    output = capsys.readouterr()
    assert json.loads(output.out)["data"]["status"] == "invalid_archive"
    assert "verified archive" in output.err
    assert not (optimizer_home / "platform-tools").exists()
    assert find_adb() is None


def test_unsupported_platform_reports_cli_guidance(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("PATH", str(tmp_path))
    # Patch the setup guard without modifying sys.platform for the test runner.
    monkeypatch.setattr(setup, "sys", type("Linux", (), {"platform": "linux"}))
    assert main(["--json", "setup", "adb", "--confirm"]) == 2
    output = capsys.readouterr()
    assert json.loads(output.out)["data"]["status"] == "unsupported_platform"
    assert "install Android Platform-Tools using the README" in output.err
