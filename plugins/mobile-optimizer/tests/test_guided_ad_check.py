"""One owner-initiated popup observation against synthetic Android records."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import pytest

from fakes import FakePhone, fixture
from mobopt.android import ad_check, security
from mobopt.android.adb import AdbError
from mobopt.render import to_json

WINDOWS = fixture("ad_check_windows.txt")
NO_POPUP = ad_check.WINDOW_SECTION + "  Window #0" + WINDOWS.split("  Window #1", 1)[1]
COMMAND = "dumpsys -t 4 window windows"
IDENTITY = {
    "package": "example.overlay",
    "version_code": "42",
    "version_name": "1.2",
    "first_install_time": "2025-01-30 14:31:45",
    "last_update_time": "2025-02-11 08:15:27",
    "apk_paths": ["/data/app/example.overlay/base.apk"],
}


def test_evidence_records_visible_overlay_instead_of_foreground_app(
    monkeypatch, optimizer_home
):
    phone = FakePhone(outputs={COMMAND: WINDOWS})
    identity_calls = []

    def read_identity(device, package, *, timeout, expected_uid=None):
        assert timeout == 2
        assert device is phone
        assert device.commands[-1] == COMMAND
        identity_calls.append((package, expected_uid))
        return IDENTITY

    monkeypatch.setattr(security, "read_identity", read_identity)

    assert ad_check.observe(phone).tables[0].title == "Candidate app overlay"
    [preview] = optimizer_home.rglob("guided-ad-preview-*.json")
    assert list(optimizer_home.rglob("guided-ad-check-*.json")) == []
    assert "did not establish" in ad_check.observe(phone, before=str(preview)).notes[0]
    phone.outputs[COMMAND] = NO_POPUP
    report = ad_check.observe(phone, before=str(preview))
    assert identity_calls == [("example.overlay", 10123), ("example.overlay", None)]
    [evidence_file] = optimizer_home.rglob("guided-ad-check-*.json")
    if os.name == "posix":
        assert evidence_file.stat().st_mode & 0o777 == 0o600
    evidence = json.loads(evidence_file.read_text())
    observed_at = evidence["observation"]["time"]
    assert datetime.fromisoformat(observed_at).tzinfo == timezone.utc
    assert evidence == {
        "kind": "guided-ad-check",
        "serial": phone.serial,
        "observation": {
            "package": "example.overlay",
            "window_type": "APPLICATION_OVERLAY",
            "time": observed_at,
        },
        "identity": IDENTITY,
    }
    assert report.tables[0].rows == [
        ["example.overlay", "APPLICATION_OVERLAY", observed_at, "1.2", "42"]
    ]
    assert "example.reader" not in to_json(report)
    assert "An example popup title" not in evidence_file.read_text() + to_json(report)


@pytest.mark.parametrize(
    ("snapshot", "reason"),
    [
        (
            WINDOWS.replace("ty=BASE_APPLICATION", "ty=APPLICATION_PANEL"),
            "possible popup without reliable app attribution",
        ),
        (
            WINDOWS.replace("ty=BASE_APPLICATION", "ty=APPLICATION_OVERLAY"),
            "Several visible app overlays",
        ),
        (
            WINDOWS.replace("ty=BASE_APPLICATION", "ty=2032"),
            "possible popup without reliable app attribution",
        ),
        (
            WINDOWS.replace("Surface: shown=true", "Surface: shown=false", 1),
            "may have disappeared",
        ),
        (
            WINDOWS.replace("mObscured=false", "mObscured=true", 1),
            "may have disappeared",
        ),
        (
            WINDOWS.replace("isOnScreen=true", "isOnScreen=false", 1),
            "may have disappeared",
        ),
        (
            WINDOWS.replace("isVisible=true", "", 1),
            "possible popup without reliable app attribution",
        ),
        (
            WINDOWS.replace("package=example.overlay", "package=android", 1),
            "possible popup without reliable app attribution",
        ),
        (
            WINDOWS.replace("mOwnerUid=10123", "mOwnerUid=1010123", 1),
            "possible popup without reliable app attribution",
        ),
        (
            WINDOWS.replace("ty=APPLICATION_OVERLAY", "ty=BASE_APPLICATION"),
            "may have disappeared",
        ),
        (WINDOWS.split("  mGlobalConfiguration=")[0], "complete window snapshot"),
        (
            "mCurrentFocus=Window{00abc u0 example.overlay/.Activity}",
            "complete window snapshot",
        ),
    ],
)
def test_incomplete_or_ambiguous_snapshot_stays_in_review(
    snapshot, reason, optimizer_home
):
    phone = FakePhone(outputs={COMMAND: snapshot})

    report = ad_check.observe(phone)

    assert reason in report.notes[0]
    assert report.tables == []
    assert phone.commands == [COMMAND]
    assert list(optimizer_home.rglob("*.json")) == []
    assert "long-press" in to_json(report)
    assert "Site settings → Notifications" in to_json(report)


def test_visibility_check_ignores_hidden_secondary_overlays(
    monkeypatch, optimizer_home
):
    second_window = WINDOWS.replace("ty=BASE_APPLICATION", "ty=APPLICATION_OVERLAY")
    phone = FakePhone(
        outputs={
            COMMAND: second_window.replace(
                "An example foreground title}:\n      Surface: shown=true",
                "An example foreground title}:\n      Surface: shown=false",
            )
        }
    )
    monkeypatch.setattr(security, "read_identity", lambda *args, **kwargs: IDENTITY)

    assert ad_check.observe(phone).tables[0].rows[0][0] == "example.overlay"
    assert len(list(optimizer_home.rglob("*.json"))) == 1


def test_exit_animation_is_not_evidence(optimizer_home):
    snapshot = WINDOWS.replace(
        "    mHasSurface=",
        "    mAnimatingExit=true mRemoved=false\n    mHasSurface=",
        1,
    )
    phone = FakePhone(outputs={COMMAND: snapshot})

    report = ad_check.observe(phone)

    assert "may have disappeared" in report.notes[0]
    assert list(optimizer_home.rglob("*.json")) == []


def test_identity_unavailable_remains_in_review(monkeypatch, optimizer_home):
    phone = FakePhone(outputs={COMMAND: WINDOWS})
    monkeypatch.setattr(security, "read_identity", lambda *args, **kwargs: None)

    assert "could not be matched" in ad_check.observe(phone).notes[0]
    assert list(optimizer_home.rglob("*.json")) == []


def test_snapshot_is_bounded_and_adb_errors_are_private(monkeypatch, optimizer_home):
    phone = FakePhone()

    def failed_shell(command, timeout):
        assert command == COMMAND
        assert timeout == 5
        raise AdbError("An example popup title")

    monkeypatch.setattr(phone, "shell", failed_shell)

    report = ad_check.observe(phone)
    assert "snapshot could not be read" in report.notes[0]
    assert "An example popup title" not in to_json(report)
    assert list(optimizer_home.rglob("*.json")) == []
