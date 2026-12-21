"""Simulated phone to CLI, including desktop's exact streaming transport."""

import json
import os
import subprocess
import sys

import pytest

from fakes import FIXTURES
from mobopt.android import browser
from mobopt.cli import main


@pytest.fixture
def ready(monkeypatch):
    if os.name == "nt":
        pytest.skip("fake adb uses a Unix shebang")
    monkeypatch.setenv(
        "PATH", str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"]
    )
    monkeypatch.setenv("FAKE_ADB_STATE", "device")
    monkeypatch.setenv("FAKE_SCAN", "empty")


def test_progress_matches_standalone_report(ready, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_SCAN", "large")
    args = ["--json", "--serial", "FAKE123", "files", "scan"]
    assert main([*args, "--stream"]) == 0
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    first = events[0]["data"]
    assert first["status"] == "scanning"
    assert first["count"] == len(first["files"]) == 200
    assert all(event["event"] == "batch" for event in events[:-1])
    final = events[-1]
    assert final["event"] == "final"
    assert final["data"]["gaps"] == ["/sdcard/Restricted"]
    assert final["data"]["status"] == "partial"
    assert (final["data"]["count"], final["data"]["bytes"]) == (20000, 200000)
    assert main(args) == 0
    full = json.loads(capsys.readouterr().out)["data"]
    files = full.pop("files")
    assert full == final["data"]
    assert files == [f for batch in events[:-1] for f in batch["data"]["files"]]
    assert len({f["id"] for f in files}) == 20000
    assert [f["path"] for f in files] == [
        f"/sdcard/DCIM/IMG_{i}.jpg" for i in range(20000)
    ]


def test_scope_and_identity(monkeypatch):
    paths = [
        "/sdcard/Download/Trip.pdf",
        "/sdcard/Android/media/com.whatsapp/WhatsApp/Media/Trip.pdf",
        "/storage/0A1B-2C3D/Telegram/Media/Trip.pdf",
    ]
    excluded = [
        "/sdcard/DCIM/.Thumbnails/1.jpg",
        "/sdcard/Android/Data/app/2.jpg",
        "/sdcard/App/cache/3.jpg",
        "/sdcard/Android/obb/app/4.jpg",
        "/sdcard/../data/app/5.jpg",
    ]
    lines = [f"24\t1700000000\t{path}" for path in [*paths, paths[0], *excluded]]
    lines.extend(["done:0:/sdcard/", "done:0:/storage/0A1B-2C3D/"])
    monkeypatch.setattr(browser, "scan_lines", lambda device: iter(lines))
    data = browser.scan(browser.Device("A")).data
    assert [f["path"] for f in data["files"]] == paths
    assert len({f["id"] for f in data["files"]}) == 3
    assert data["count"] == 3 and data["bytes"] == 72
    assert "/sdcard/Android/media/com.whatsapp" in data["sources"]
    assert (
        data["files"][0]["id"]
        != browser.scan(browser.Device("B")).data["files"][0]["id"]
    )


def test_empty_is_not_failure(ready, monkeypatch, capsys):
    args = ["--json", "files", "scan", "--stream"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["data"]["status"] == "complete"
    monkeypatch.setenv("FAKE_SCAN", "lost")
    assert main(args) == 2
    assert json.loads(capsys.readouterr().out)["data"]["status"] == "failed"
    monkeypatch.setenv("FAKE_ADB_STATE", "absent")
    assert main(args) == 2
    assert json.loads(capsys.readouterr().out)["data"]["error"] == "no_device"


def test_cancel_stalled_adb(ready, monkeypatch):
    monkeypatch.setenv("FAKE_SCAN", "blocked")
    script = FIXTURES.parents[1] / "scripts" / "mobile_optimizer.py"
    args = [
        sys.executable,
        str(script),
        "--json",
        "files",
        "scan",
        "--stream",
        "--cancel-on-eof",
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        first = json.loads(proc.stdout.readline())
        assert first["event"] == "batch"
        proc.stdin.close()
        assert proc.wait(timeout=4) == 130
        assert json.loads(proc.stdout.readline())["data"]["status"] == "cancelled"


def test_categories_and_filter_snapshot_agree(ready, monkeypatch, capsys):
    import io

    monkeypatch.setenv("FAKE_SCAN", "filters")
    prefix = ["--json", "--serial=FAKE123", "files"]

    def cli(*args):
        assert main([*prefix, *args]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    full = cli("scan")
    assert full["count"] == 11
    assert full["bytes"] == 10130
    assert [file["origin"] for file in full["files"]] == [
        "whatsapp",
        "whatsapp",
        "whatsapp-business",
        "downloads",
        "telegram",
        "downloads",
        "screenshots",
        "downloads",
        "screen-recordings",
        "camera",
        "shared",
    ]
    assert {cat for file in full["files"] for cat in file["categories"]} >= {
        "camera-photo",
        "screenshot",
        "screen-recording",
        "video",
        "messaging-media",
        "download",
        "document",
        "audio",
        "apk",
    }
    by_origin = cli(
        "scan",
        "--source",
        "whatsapp",
        "--category",
        "messaging-media",
        "--name",
        "maRE",
        "--exact-name",
        "--min-bytes",
        "100",
        "--max-bytes",
        "110",
    )
    assert [file["id"] for file in by_origin["files"]] == [
        file["id"] for file in full["files"][:2]
    ]
    assert (by_origin["count"], by_origin["bytes"]) == (2, 210)
    bounded = cli(
        "scan",
        "--source",
        "whatsapp",
        "--category",
        "video",
        "--name",
        "mare.mp4",
        "--exact-name",
        "--min-bytes",
        "110",
        "--max-bytes",
        "110",
    )
    assert [file["id"] for file in bounded["files"]] == [full["files"][1]["id"]]
    no_matches = cli(
        "scan", "--source", "telegram", "--category", "video", "--name", "MARE"
    )
    assert no_matches["status"] == "complete" and no_matches["count"] == 0
    screenshots = cli("scan", "--category", "screenshot")
    assert [file["id"] for file in screenshots["files"]] == [full["files"][6]["id"]]
    assert [file["id"] for file in screenshots["uncertain"]] == [full["files"][7]["id"]]
    request = {
        "serial": "FAKE123",
        "criteria": {"category": "screenshot"},
        "files": full["files"],
    }
    monkeypatch.setenv("FAKE_ADB_STATE", "absent")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
    filtered = cli("filter")
    assert filtered["matching"] == [screenshots["files"][0]["id"]]
    assert filtered["uncertain"] == [screenshots["uncertain"][0]["id"]]


def test_largest_videos_after_filter_keep_order_and_stream_totals(
    ready, monkeypatch, capsys
):
    monkeypatch.setenv("FAKE_SCAN", "space-goal")
    args = ["--json", "files", "scan", "--category", "video", "--largest", "5"]
    assert main(args) == 0
    data = json.loads(capsys.readouterr().out)["data"]
    files = data.pop("files")
    assert [file["path"].split("/")[-1] for file in files] == [
        "VID_unknown.mp4",
        "VID_20240101.mp4",
        "VID_20240102.mp4",
        "VID_20240103.mp4",
        "VID_20230101.mp4",
    ]
    assert data["count"] == 5
    assert data["bytes"] == sum(file["size"] for file in files)
    assert main([*args, "--stream"]) == 0
    batch, final = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert batch["data"]["files"] == files
    assert batch["data"]["uncertain"] == data.pop("uncertain") == []
    assert final["data"] == data
