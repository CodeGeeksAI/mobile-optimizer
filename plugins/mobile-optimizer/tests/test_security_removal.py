"""Report-based uninstalls on a simulated phone with invented evidence."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from fakes import FakePhone, fixture
from mobopt import clamav, cli, runlog
from mobopt.android import ad_check, security, security_removal
from mobopt.errors import OptimizerError

PACKAGE = "net.example.clock"
FINDING = "Test.LocalMarker"
VERSION = "41"


def removal_phone(package=PACKAGE, *, shipped=False):
    apk = f"/data/app/random/{package}/base.apk"
    entry = f"package:{package} installer=net.example.store\n"
    return FakePhone(
        files={apk: b"harmless test data"},
        outputs={
            "pm list packages --user 0 -i": entry,
            "pm list packages -s -i": entry if shipped else "",
            "pm list packages -3 -i": entry if not shipped else "",
            f"pm path --user 0 {package}": f"package:{apk}\n",
            f"dumpsys package {package}": fixture("security-package.txt").replace(
                PACKAGE, package
            ),
            "settings get secure": "net.example.keyboard/.InputService\n",
            "cmd package resolve-activity": "net.example.home/.Launcher\n",
            "am get-current-user": "0\n",
            f"pm uninstall --user 0 --versionCode {VERSION} {package}": "Success\n",
        },
    )


def scanned_report(monkeypatch, optimizer_home, phone):
    scanner = SimpleNamespace(
        problem=None,
        version="ClamAV test",
        signature_date=None,
        check=lambda _folder, names: {
            name: (clamav.DETECTED, FINDING) for name in names
        },
    )
    monkeypatch.setattr(clamav.Scanner, "discover", lambda _folder: scanner)
    security.scan(phone)
    return next(optimizer_home.rglob("security-*.json"))


def edit_report(path: Path, edit):
    document = json.loads(path.read_text(encoding="utf-8"))
    edit(document)
    path.write_text(json.dumps(document), encoding="utf-8")


def test_scanned_detection_previews_then_removes_exact_version(
    monkeypatch, optimizer_home, capsys
):
    phone = removal_phone()
    path = scanned_report(monkeypatch, optimizer_home, phone)

    report = security_removal.uninstall(phone, path, PACKAGE)

    assert report.tables[0].rows == [
        ["Clock", PACKAGE, "4.1", VERSION, f"ClamAV detected {FINDING} in base.apk"]
    ]
    assert "removes the app and its data" in report.notes[0]
    assert "app data is lost" in report.notes[1]
    assert "--confirm" in report.notes[2]
    assert phone.sent("pm uninstall") == []
    assert runlog.read_journal() == []

    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    monkeypatch.setattr(cli, "require_usb", lambda serial: None)
    args = ["--json", "security", "uninstall", "--report", str(path), PACKAGE]
    assert cli.main([*args, "--confirm"]) == 0
    applied = json.loads(capsys.readouterr().out)

    command = f"pm uninstall --user 0 --versionCode {VERSION} {PACKAGE}"
    assert phone.sent("pm uninstall") == [command]
    assert phone.commands[-3:] == [
        f"dumpsys package {PACKAGE}",
        f"pm path --user 0 {PACKAGE}",
        command,
    ]
    assert applied["notes"][-1] == "Done."
    started, entry = runlog.read_journal()
    assert started["action"] == "uninstall started"
    assert entry["action"] == "uninstall" and entry["undo"] is None
    assert command in entry["detail"]


def test_attributed_overlay_removes_shipped_app_from_only_user_zero(optimizer_home):
    phone = removal_phone(shipped=True)
    phone.outputs[ad_check.WINDOW_COMMAND] = (
        fixture("ad_check_windows.txt")
        .replace("example.overlay", PACKAGE)
        .replace("10123", "10234")
    )
    ad_check.observe(phone)
    [observation] = optimizer_home.rglob("guided-ad-preview-*.json")
    phone.outputs[ad_check.WINDOW_COMMAND] = (
        ad_check.WINDOW_SECTION
        + "  Window #0"
        + phone.outputs[ad_check.WINDOW_COMMAND].split("  Window #1", 1)[1]
    )
    ad_check.observe(phone, before=str(observation))
    path = next(optimizer_home.rglob("guided-ad-check-*.json"))

    preview = security_removal.uninstall(phone, path, PACKAGE)
    row = preview.tables[0].rows[0]
    assert row[:4] == ["Clock", PACKAGE, "4.1", VERSION]
    assert "visible APPLICATION_OVERLAY" in row[4]
    assert "The undo restores app access only" in preview.notes[0]
    assert phone.sent("pm uninstall") == []

    security_removal.uninstall(phone, path, PACKAGE, confirm=True)
    assert phone.sent("pm uninstall") == [
        f"pm uninstall --user 0 --versionCode {VERSION} {PACKAGE}"
    ]
    started, entry = runlog.read_journal()
    assert started["action"] == "uninstall started"
    assert entry["undo"] == (
        f"adb -s {phone.serial} shell cmd package install-existing --user 0 {PACKAGE}"
    )


@pytest.mark.parametrize(
    ("edit", "reason"),
    [
        (lambda doc: doc.update(serial="OTHER999"), "different phone"),
        (
            lambda doc: doc["apps"][0].update(identity=None),
            "no verified installed identity",
        ),
        (lambda doc: doc["apps"][0].update(components=[]), "no antivirus detection"),
        (
            lambda doc: doc["apps"][0].update(package="net.example.other"),
            "select one app",
        ),
        (
            lambda doc: doc["apps"][0].update(coverage="not scanned"),
            "no antivirus detection",
        ),
        (
            lambda doc: doc["apps"][0]["components"][0].update(status="review"),
            "no antivirus detection",
        ),
    ],
)
def test_unbound_or_weak_scan_evidence_is_rejected(
    monkeypatch, optimizer_home, edit, reason
):
    phone = removal_phone()
    path = scanned_report(monkeypatch, optimizer_home, phone)
    edit_report(path, edit)

    phone.commands.clear()
    with pytest.raises(OptimizerError, match=reason):
        security_removal.uninstall(phone, path, PACKAGE, confirm=True)
    assert phone.commands == []
    assert runlog.read_journal() == []


def test_report_must_be_local_to_the_phone(monkeypatch, optimizer_home, tmp_path):
    phone = removal_phone()
    path = scanned_report(monkeypatch, optimizer_home, phone)
    external = tmp_path / path.name
    path.rename(external)
    path.symlink_to(external)

    for report in (external, path):
        with pytest.raises(
            OptimizerError, match="local Mobile Optimizer security report"
        ):
            security_removal.uninstall(phone, report, PACKAGE, confirm=True)
    assert phone.sent("pm uninstall") == []


def test_ambiguous_window_is_not_removal_evidence(optimizer_home):
    phone = removal_phone()
    document = {
        "kind": "guided-ad-check",
        "serial": phone.serial,
        "identity": security.read_identity(phone, PACKAGE),
        "observation": {
            "package": PACKAGE,
            "window_type": "BASE_APPLICATION",
            "time": "2026-01-02T03:04:05+00:00",
        },
    }
    path = runlog.run_directory(phone.serial) / "guided-ad-check-test.json"
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(OptimizerError, match="no reliably attributed overlay"):
        security_removal.uninstall(phone, path, PACKAGE, confirm=True)
    assert phone.sent("pm uninstall") == []


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("versionCode=41", "versionCode=42"),
        ("2024-01-02 03:04:05", "2025-01-02 03:04:05"),
        ("installed=true", "installed=false"),
    ],
)
def test_approved_uninstall_rechecks_installed_identity(
    monkeypatch, optimizer_home, before, after
):
    phone = removal_phone()
    path = scanned_report(monkeypatch, optimizer_home, phone)
    security_removal.uninstall(phone, path, PACKAGE)
    metadata_command = f"dumpsys package {PACKAGE}"
    phone.outputs[metadata_command] = phone.outputs[metadata_command].replace(
        before, after
    )

    with pytest.raises(OptimizerError, match="fresh security report"):
        security_removal.uninstall(phone, path, PACKAGE, confirm=True)
    assert phone.sent("pm uninstall") == []
    assert runlog.read_journal() == []


@pytest.mark.parametrize(
    ("package", "reason"),
    [
        ("com.android.systemui", "phone needs it"),
        ("net.example.keyboard", "keyboard in use"),
        ("net.example.home", "home screen in use"),
    ],
)
def test_detections_cannot_bypass_protected_package_checks(
    monkeypatch, optimizer_home, package, reason
):
    phone = removal_phone(package)
    path = scanned_report(monkeypatch, optimizer_home, phone)

    with pytest.raises(OptimizerError, match=reason):
        security_removal.uninstall(phone, path, package)
    assert phone.sent("pm uninstall") == []
    assert runlog.read_journal() == []


def test_android_rejection_is_reported_and_leaves_no_applied_entry(
    monkeypatch, optimizer_home
):
    phone = removal_phone()
    path = scanned_report(monkeypatch, optimizer_home, phone)
    command = f"pm uninstall --user 0 --versionCode {VERSION} {PACKAGE}"
    phone.outputs[command] = (
        "Failure [version does not match; Success was not returned]\n"
    )

    security_removal.uninstall(phone, path, PACKAGE)

    with pytest.raises(OptimizerError, match="version does not match"):
        security_removal.uninstall(phone, path, PACKAGE, confirm=True)
    assert phone.sent("pm uninstall") == [command]
    assert [entry["action"] for entry in runlog.read_journal()] == ["uninstall started"]


def test_confirmation_requires_and_binds_prior_preview(monkeypatch, optimizer_home):
    phone = removal_phone()
    path = scanned_report(monkeypatch, optimizer_home, phone)

    with pytest.raises(OptimizerError, match="preview this exact report"):
        security_removal.uninstall(phone, path, PACKAGE, confirm=True)
    security_removal.uninstall(phone, path, PACKAGE)
    edit_report(
        path,
        lambda doc: doc["apps"][0]["components"][0].update(detail="Test.NewFinding"),
    )
    with pytest.raises(OptimizerError, match="preview this exact report"):
        security_removal.uninstall(phone, path, PACKAGE, confirm=True)
    assert phone.sent("pm uninstall") == []


def test_journal_failure_before_uninstall_leaves_the_phone_unchanged(
    monkeypatch, optimizer_home
):
    phone = removal_phone()
    path = scanned_report(monkeypatch, optimizer_home, phone)
    security_removal.uninstall(phone, path, PACKAGE)

    def fail_journal(*args):
        raise PermissionError("local journal unavailable")

    monkeypatch.setattr(runlog, "record", fail_journal)
    with pytest.raises(
        OptimizerError, match="cannot write the local uninstall journal"
    ):
        security_removal.uninstall(phone, path, PACKAGE, confirm=True)
    assert phone.sent("pm uninstall") == []
