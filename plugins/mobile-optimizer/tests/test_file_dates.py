"""Date semantics at both the standalone CLI and local snapshot boundaries."""

import io
import json
import os

import pytest

from fakes import FIXTURES
from mobopt.cli import main


@pytest.fixture
def cli(monkeypatch, capsys):
    if os.name == "nt":
        pytest.skip("fake adb uses a Unix shebang")
    monkeypatch.setenv(
        "PATH", str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"]
    )
    monkeypatch.setenv("FAKE_ADB_STATE", "device")
    monkeypatch.setenv("FAKE_SCAN", "dates")

    def invoke(*args, failure=False):
        assert main(["--json", "--serial=FAKE123", "files", *args]) == (
            2 if failure else 0
        )
        output = capsys.readouterr()
        if failure:
            return output.err
        return json.loads(output.out)["data"]

    return invoke


def test_summer_calendar_and_metadata(cli, monkeypatch):
    summer = cli("scan", "--date-from", "2024-06-01", "--date-to", "2024-08-31")
    assert [item["date"] for item in summer["files"]] == [
        {"day": "2024-06-01", "source": "capture"},
        {"day": "2024-08-31", "source": "capture-filename"},
        {"day": "2024-08-31", "source": "acquisition"},
        {"day": "2024-07-05", "source": "download-record"},
    ]
    assert [item["date"]["source"] for item in summer["uncertain"]] == [
        "invalid-filename",
        "missing",
    ]
    files = cli("scan")["files"]
    request = {"files": files, "serial": "FAKE123", "criteria": summer["criteria"]}
    monkeypatch.setenv("FAKE_ADB_STATE", "absent")
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(request)))
    local = cli("filter")
    for group, key in [("matching", "files"), ("uncertain", "uncertain")]:
        assert local[group] == [item["id"] for item in summer[key]]
        assert [local["dates"][identity] for identity in local[group]] == [
            item["date"] for item in summer[key]
        ]


def test_explicit_basis_and_unsupported_receipt(cli):
    wa = ["scan", "--source", "whatsapp"]
    january = cli(*wa, "--date-from", "2026-01-01")
    assert january["files"][0]["date"] == {
        "day": "2026-01-04",
        "source": "app-file-filename",
    }
    december = cli(*wa, "--date-basis", "capture", "--date-to", "2025-12-31")
    assert december["files"][0]["date"] == {"day": "2025-12-15", "source": "capture"}
    assert january["files"][0]["id"] == december["files"][0]["id"]
    assert (
        cli(*wa, "--date-basis", "capture", "--date-from", "2026-01-01")["count"] == 0
    )
    assert "cannot prove" in cli(*wa, "--date-basis", "message", failure=True)
    assert "valid calendar" in cli(*wa, "--date-from", "2024-02-31", failure=True)
    assert "on or before" in cli(
        *wa, "--date-from", "2026-01-01", "--date-to", "2024-01-01", failure=True
    )
    assert (
        cli("scan", "--name", "trip.pdf", "--date-from", "2023-01-01")["files"][0][
            "date"
        ]["source"]
        == "modified"
    )
    assert cli("scan", "--date-basis", "modified")["count"] == 10


def test_latest_photos_use_capture_time_then_filename_dates_across_scan_and_filter(
    cli, monkeypatch
):
    monkeypatch.setenv("FAKE_SCAN", "ranking")
    result = cli("scan", "--category", "photo", "--latest", "5")
    assert [item["path"].split("/")[-1] for item in result["files"]] == [
        "photo_0.jpg",
        "photo_1.jpg",
        "IMG_20261220.jpg",
        "IMG_20261219.jpg",
        "IMG_20261218.jpg",
    ]
    assert [item["path"] for item in result["uncertain"]] == [
        "/sdcard/DCIM/Camera/undated.jpg"
    ]
    files = cli("scan")["files"]
    payload = {
        "serial": "FAKE123",
        "criteria": result["criteria"],
        "files": files[::-1],
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    assert cli("filter")["matching"] == [item["id"] for item in result["files"]]
    assert "either largest or latest" in cli(
        "scan", "--latest", "5", "--largest", "3", failure=True
    )
    assert "9999" in cli("scan", "--latest", "0", failure=True)


def test_latest_photos_can_use_capture_if_download_record_is_absent(cli, monkeypatch):
    monkeypatch.setenv("FAKE_SCAN", "photos")
    args = ("scan", "--category", "photo", "--latest", "5")
    path = "/sdcard/Download/PXL_20231110.jpg"
    auto = cli(*args)
    assert any(
        item["path"] == path and item["date"]["source"] == "capture"
        for item in auto["files"]
    )
    explicit = cli(*args, "--date-basis", "download")
    assert path in {item["path"] for item in explicit["uncertain"]}


def test_calendar_images_use_verified_capture_without_inventing_download_date(
    cli, monkeypatch
):
    monkeypatch.setenv("FAKE_SCAN", "photos")
    args = (
        "scan",
        "--category",
        "image",
        "--date-from",
        "2023-11-01",
        "--date-to",
        "2023-11-30",
    )
    path = "/sdcard/Download/PXL_20231110.jpg"
    result = cli(*args)
    assert any(
        item["path"] == path and item["date"]["source"] == "capture"
        for item in result["files"]
    )
    for option in (("--date-basis", "download"), ("--source", "downloads")):
        specific = cli(*args, *option)
        assert path in {item["path"] for item in specific["uncertain"]}
