"""A successful report does not necessarily mean a usable phone."""

import json
import os

import pytest
from fakes import FIXTURES
from mobopt.cli import main


@pytest.mark.skipif(os.name == "nt", reason="fake adb uses a Unix shebang")
def test_connection_sequence(monkeypatch, capsys):
    monkeypatch.setenv(
        "PATH", str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"]
    )
    for state, status in (
        ("absent", "no_device"),
        ("unauthorized", "unauthorized"),
        ("offline", "offline"),
        ("device", "ready"),
        ("absent", "no_device"),
    ):
        monkeypatch.setenv("FAKE_ADB_STATE", state)
        assert main(["--json", "doctor"]) == 0
        report = json.loads(capsys.readouterr().out)
        assert report["tables"][0]["title"] == "Attached devices"
        data = report["data"]
        assert data["status"] == status
        if status != "ready":
            assert "phone" not in data
            assert report["notes"][-1].startswith("Not ready:")
            continue
        assert data["phone"] == {
            "serial": "FAKE123",
            "model": "Test Phone",
            "manufacturer": "Example",
            "android": "15",
            "api_level": "35",
            "security_patch": "2026-01-01",
            "adb_version": "1.0.41",
            "battery": 75,
            "total": 235730924 * 1024,
            "free": 129391136 * 1024,
        }
        assert report["notes"][0] == "adb found: Android Debug Bridge version 1.0.41"
        assert ["Security patch", "2026-01-01"] in report["tables"][1]["rows"]


def test_missing_adb(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert main(["--json", "doctor"]) == 2
    output = capsys.readouterr()
    assert json.loads(output.out)["data"] == {"status": "missing_adb", "devices": []}
    assert "install Android platform-tools" in output.err
    assert main(["doctor"]) == 2
    assert capsys.readouterr().out == ""


@pytest.mark.skipif(os.name == "nt", reason="fake adb uses a Unix shebang")
def test_profiles_use_serial_even_with_duplicate_names(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv(
        "PATH", str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"]
    )
    monkeypatch.setenv("FAKE_ADB_STATE", "pair")

    def read(*args):
        assert main(["--json", *args]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    assert read("doctor")["status"] == "multiple_devices"
    assert read("profiles")["profiles"] == []
    for serial, level in [("FAKE123", 75), ("FAKE456", 56)]:
        check = read("--serial", serial, "doctor")
        assert check["phone"]["serial"] == serial
        assert check["phone"]["battery"] == level
        assert len(check["devices"]) == 2
        rename = ["--serial", serial, "profiles", "--name", "Camera"]
        assert read(*rename)["profiles"][0]["name"] == ""
        assert read(*rename, "--confirm")["profiles"][0]["name"] == "Camera"
    assert read("--serial", "missing", "doctor")["status"] == "no_device"
    monkeypatch.setenv("PATH", str(tmp_path))
    saved = read("profiles")["profiles"]
    assert [item["serial"] for item in saved] == ["FAKE123", "FAKE456"]
    assert all(item["name"] == "Camera" and item["last_seen"] for item in saved)
    clear = ["--serial", "FAKE123", "profiles", "--name="]
    assert read(*clear)["profiles"][0]["name"] == "Camera"
    assert read(*clear, "--confirm")["profiles"][0]["name"] == ""
    after_clear = read("profiles")["profiles"]
    assert after_clear[0] == {**saved[0], "name": ""}
    assert after_clear[1] == saved[1]
    assert main(["profiles", "--name", "No target", "--confirm"]) == 2
    assert "--serial" in capsys.readouterr().err


@pytest.mark.skipif(os.name == "nt", reason="fake adb uses a Unix shebang")
def test_doctor_preserves_phone_on_missing_capacity(monkeypatch, capsys):
    monkeypatch.setenv(
        "PATH", str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"]
    )
    monkeypatch.setenv("FAKE_ADB_STATE", "device")
    monkeypatch.setenv("FAKE_STORAGE", "failed")
    assert main(["--json", "doctor"]) == 0
    data = json.loads(capsys.readouterr().out)["data"]
    assert data["status"] == "ready"
    assert data["phone"]["free"] is None
    assert data["phone"]["total"] is None
    assert data["phone"]["battery"] == 75
