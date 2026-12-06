"""Local scanner, package identity and coverage, using only invented device data."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from fakes import FakePhone, fixture
from mobopt import clamav
from mobopt.android import security
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError

PACKAGE = "net.example.clock"
ROOT = "/data/app/~~random/net.example.clock-aa==/"
PATH_COMMAND = f"pm path --user 0 {PACKAGE}"


class ScanPhone(FakePhone):
    def __init__(self):
        super().__init__(
            files={
                ROOT + "base.apk": b"ordinary content",
                ROOT + "en.apk": b"test marker",
            },
            outputs={
                "am get-current-user": "0\n",
                "pm list packages --user 0 -i": f"package:{PACKAGE} installer=net.example.store\n",
                f"dumpsys package {PACKAGE}": fixture("security-package.txt"),
                PATH_COMMAND: "\n".join(
                    f"package:{ROOT}{n}.apk" for n in ("base", "en", "xx")
                ),
            },
        )
        self.pulled = []

    def pull(self, phone_path, local_path, timeout):
        self.pulled.append(phone_path)
        if phone_path not in self.files:
            raise AdbError("cannot read")
        super().pull(phone_path, local_path, timeout)


def simulate_engine(monkeypatch, *, broken=False):
    monkeypatch.setattr(clamav.shutil, "which", lambda _: "clamscan")

    def scanner(command, **kwargs):
        if command[1:] == ["--version"]:
            return subprocess.CompletedProcess(
                command, 0, "ClamAV 1.4.0/123/Thu Oct 10 2024\n"
            )
        assert "--alert-exceeds-max=yes" in command
        folder = kwargs["cwd"]
        if broken:
            return subprocess.CompletedProcess(command, 2, "database unavailable")
        lines = []
        detected = False
        for arg in command[1:]:
            if arg.startswith("--"):
                continue
            if (folder / arg).read_bytes() == b"test marker":
                lines.append(f"{arg}: Test.LocalMarker FOUND")
                detected = True
            else:
                lines.append(f"{arg}: OK")
        return subprocess.CompletedProcess(command, int(detected), "\n".join(lines))

    monkeypatch.setattr(clamav.subprocess, "run", scanner)


def test_scan_preserves_detection_and_reports_unreadable_split(
    monkeypatch, optimizer_home
):
    simulate_engine(monkeypatch)
    phone = ScanPhone()
    report = security.scan(phone)
    (path,) = optimizer_home.rglob("*.json")
    assert [p for p in optimizer_home.rglob("*") if p.is_file()] == [path]
    if os.name == "posix":
        assert path.stat().st_mode & 0o077 == 0
    data = json.loads(path.read_text())
    assert data["serial"] == "FAKE123" and data["kind"] == "app-security-scan"
    (app,) = data["apps"]
    assert app["package"] == PACKAGE and app["name"] == "Clock"
    assert app["installer"] == "net.example.store"
    assert (
        app["identity"]["version_code"] == "41"
        and app["identity"]["version_name"] == "4.1"
    )
    assert app["identity"]["first_install_time"] == "2024-01-02 03:04:05"
    assert app["coverage"] == "detection; incomplete coverage"
    assert [(c["name"], c["status"]) for c in app["components"]] == [
        ("base.apk", "no detection"),
        ("en.apk", "detected"),
        ("xx.apk", "not scanned"),
    ]
    assert app["components"][1]["detail"] == "Test.LocalMarker"
    assert "Checked 1/1 inventoried apps and 2/3 listed APKs." in report.notes
    assert data["signature_date"] == "Thu Oct 10 2024"


@pytest.mark.parametrize("reason", ["missing", "no database"])
def test_scanner_unavailable_preserves_inventory_and_skips_pulls(
    monkeypatch, optimizer_home, reason
):
    if reason == "missing":
        monkeypatch.setattr(clamav.shutil, "which", lambda _: None)
    else:
        simulate_engine(monkeypatch, broken=True)
    phone = ScanPhone()
    report = security.scan(phone)
    assert phone.pulled == []
    assert any("freshclam" in note for note in report.notes)
    data = json.loads(next(optimizer_home.rglob("*.json")).read_text())
    assert data["apps"][0]["coverage"] == "not scanned"
    assert data["apps"][0]["version_code"] == "41"


def test_restricted_paths_identity_and_user_scope(monkeypatch, optimizer_home):
    simulate_engine(monkeypatch)
    phone = ScanPhone()
    assert security.read_identity(phone, PACKAGE, expected_uid=10234)
    assert security.read_identity(phone, PACKAGE, expected_uid=10235) is None
    with pytest.raises(OptimizerError, match="identifier"):
        security.read_identity(phone, "not a package")
    phone.outputs[PATH_COMMAND] += (
        "\npackage:/sdcard/Download/other.apk\npackage:/data/app/../../x.apk"
    )
    assert security.read_identity(phone, PACKAGE) is None
    security.scan(phone)
    assert all(p.startswith(ROOT) for p in phone.pulled)
    assert json.loads(next(optimizer_home.rglob("*.json")).read_text())["apps"][0][
        "path_error"
    ]
    phone.outputs["am get-current-user"] = "10"
    with pytest.raises(OptimizerError, match="primary personal profile"):
        security.scan(phone)


def test_no_detection_with_complete_coverage(monkeypatch, optimizer_home):
    phone = ScanPhone()
    phone.outputs[PATH_COMMAND] = "package:" + ROOT + "base.apk"
    simulate_engine(monkeypatch)
    security.scan(phone)
    assert (
        json.loads(next(optimizer_home.rglob("*.json")).read_text())["apps"][0][
            "coverage"
        ]
        == "no detection"
    )


def test_changed_package_cannot_bind_detection(monkeypatch, optimizer_home):
    simulate_engine(monkeypatch)
    monkeypatch.setattr(security, "read_identity", lambda *args: None)
    security.scan(ScanPhone())
    app = json.loads(next(optimizer_home.rglob("*.json")).read_text())["apps"][0]
    assert app["identity"] is None and app["components"][1]["status"] == "detected"


@pytest.mark.parametrize(
    ("code", "verdict"),
    [
        (1, "Heuristics.Limits.Exceeded.MaxFileSize FOUND"),
        (1, "Heuristics.Encrypted.Zip FOUND"),
        (0, "Empty file"),
        (0, ""),
    ],
)
def test_limits_errors_and_missing_output_never_report_success(
    monkeypatch, tmp_path, code, verdict
):
    def result(command, **_):
        return subprocess.CompletedProcess(command, code, f"sample.apk: {verdict}\n")

    monkeypatch.setattr(subprocess, "run", result)
    assert (
        clamav.Scanner("clamscan").check(tmp_path, ["sample.apk"])["sample.apk"][0]
        == "not scanned"
    )


def test_timeout_and_interrupted_copy_cleanup(monkeypatch, optimizer_home):
    phone = ScanPhone()
    simulate_engine(monkeypatch)

    def abort(remote, local, timeout):
        Path(local).write_bytes(b"partial")
        raise KeyboardInterrupt

    monkeypatch.setattr(phone, "pull", abort)
    with pytest.raises(KeyboardInterrupt):
        security.scan(phone)
    assert not list(optimizer_home.rglob("*.apk"))

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("clamscan", 1)

    monkeypatch.setattr(subprocess, "run", timeout)
    assert clamav.Scanner("clamscan").check(optimizer_home, ["a.apk"])["a.apk"] == (
        "not scanned",
        "ClamAV timed out",
    )


def test_real_clamav_checks_archived_content_with_private_test_signature(
    monkeypatch, tmp_path
):
    """Run when clamscan is installed. No official databases or network are needed."""
    import hashlib
    import shutil
    import zipfile

    executable = shutil.which("clamscan")
    if executable is None:
        pytest.skip("optional local ClamAV executable unavailable")

    marker = b"Mobile Optimizer harmless synthetic antivirus integration marker.\n"
    signature = tmp_path / "synthetic.hdb"
    signature.write_text(
        f"{hashlib.md5(marker, usedforsecurity=False).hexdigest()}:{len(marker)}:Test.MobileOptimizer\n",
        encoding="ascii",
    )
    for name, payload in (
        ("normal.apk", b"innocuous ordinary content"),
        ("sample.apk", marker),
    ):
        with zipfile.ZipFile(
            tmp_path / name, "w", compression=zipfile.ZIP_DEFLATED
        ) as archive:
            archive.writestr("assets/example.txt", payload)

    run = subprocess.run

    def with_test_database(command, **kwargs):
        return run([command[0], f"--database={signature}", *command[1:]], **kwargs)

    monkeypatch.setattr(subprocess, "run", with_test_database)
    results = clamav.Scanner(executable).check(tmp_path, ["sample.apk", "normal.apk"])
    assert results["sample.apk"][0] == "detected"
    assert results["normal.apk"] == ("no detection", "")


def test_timeout_preserves_completed_positive_output(monkeypatch, tmp_path):
    def partial(*args, **kwargs):
        raise subprocess.TimeoutExpired(
            "clamscan", 10, output=b"a.apk: Test.Mock FOUND\n"
        )

    monkeypatch.setattr(subprocess, "run", partial)
    results = clamav.Scanner("clamscan").check(tmp_path, ["a.apk", "b.apk"])
    assert results == {
        "a.apk": ("detected", "Test.Mock"),
        "b.apk": ("not scanned", "ClamAV timed out"),
    }


def test_completed_verdicts_survive_other_apk_error_and_coverage_gap(
    monkeypatch, tmp_path
):
    stdout = (
        "a.apk: Test.Mock FOUND\n"
        "a.apk: Heuristics.Limits.Exceeded FOUND\n"
        "b.apk: OK\n"
        "c.apk: read failed ERROR\n"
    )
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 2, stdout),
    )

    results = clamav.Scanner("clamscan").check(tmp_path, ["a.apk", "b.apk", "c.apk"])

    assert results["a.apk"][0] == clamav.DETECTED_PARTIAL
    assert "Heuristics.Limits.Exceeded" in results["a.apk"][1]
    assert results["b.apk"] == (clamav.NO_DETECTION, "")
    assert results["c.apk"][0] == clamav.SKIPPED


def test_display_metadata_filters_android_control_characters():
    package = "net.example.clock"
    dump = fixture("security-package.txt").replace("Clock", "Cl\x1bock")
    phone = FakePhone(outputs={f"dumpsys package {package}": dump})
    assert security.package_metadata(phone, package)["name"] == "Clock"
