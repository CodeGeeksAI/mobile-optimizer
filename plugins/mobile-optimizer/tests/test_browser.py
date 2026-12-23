"""Simulated phone to CLI, including desktop's exact streaming transport."""

import io
import json
import os
import subprocess
import sys
from datetime import datetime

import pytest

from fakes import FIXTURES
from mobopt.android import browser
from mobopt.assistant import capabilities, claude, codex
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
    for data in (full, final["data"]):
        assert datetime.fromisoformat(data.pop("measured_at")).tzinfo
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


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        ([], {"pdf": (2, 200), "gpx": (1, 20), "zip": (1, 40), "xlsx": (1, 70)}),
        (
            ["--largest", "1"],
            {"pdf": (1, 120), "gpx": (0, 0), "zip": (0, 0), "xlsx": (0, 0)},
        ),
        (
            [
                "--source",
                "telegram",
                "--name",
                "trip",
                "--min-bytes",
                "20",
                "--max-bytes",
                "119",
                "--date-from",
                "2023-01-01",
                "--date-to",
                "2023-12-31",
            ],
            {"pdf": (0, 0), "gpx": (1, 20), "zip": (0, 0), "xlsx": (0, 0)},
        ),
    ],
)
def test_format_totals_match_snapshot_and_stream(
    ready, monkeypatch, capsys, extra, expected
):
    monkeypatch.setenv("FAKE_SCAN", "formats")
    args = ["--json", "--serial=FAKE123", "files"]
    options = [
        arg
        for value in (".PDF", "pdf", "GPX", "zip", "xlsx")
        for arg in ("--extension", value)
    ] + extra
    assert main([*args, "scan"]) == 0
    files = json.loads(capsys.readouterr().out)["data"]["files"]
    assert main([*args, "scan", *options]) == 0
    report = json.loads(capsys.readouterr().out)["data"]
    assert report["formats"] == {
        suffix: {"count": count, "bytes": size}
        for suffix, (count, size) in expected.items()
    }
    assert main([*args, "scan", *options, "--stream"]) == 0
    *_, final = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    request = {
        "serial": "FAKE123",
        "criteria": report["criteria"],
        "files": [*files, files[0]],
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
    assert main([*args, "filter"]) == 0
    filtered = json.loads(capsys.readouterr().out)["data"]
    assert filtered["matching"] == [file["id"] for file in report["files"]]
    for file in report["files"]:
        assert filtered["dates"][file["id"]] == file["date"]
        assert file["date"]["day"].startswith("2023-")
    for key in ("count", "bytes", "criteria", "formats"):
        assert report[key] == final["data"][key] == filtered[key]
    assert report["count"] == sum(group[0] for group in expected.values())
    assert report["bytes"] == sum(group[1] for group in expected.values())


@pytest.mark.parametrize("invalid", ["pdf.jpg", "../pdf", "*", ".", ""])
def test_only_final_suffixes(ready, capsys, invalid):
    assert main(["--json", "files", "scan", "--extension", invalid]) == 2
    assert "extensions" in capsys.readouterr().err


def test_local_chart_only_for_comparable_results(ready, monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        pytest.fail("suggestions must not contact a provider")

    for provider in (codex, claude):
        monkeypatch.setattr(provider, "explain", forbidden)
    monkeypatch.setenv("FAKE_SCAN", "formats")
    args = ["--json", "--serial=FAKE123", "files"]
    assert main([*args, "scan"]) == 0
    files = json.loads(capsys.readouterr().out)["data"]["files"]

    def compare(**criteria):
        request = {"serial": "FAKE123", "criteria": criteria, "files": files}
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        assert main([*args, "filter"]) == 0
        return json.loads(capsys.readouterr().out)["data"].get("comparison_max_bytes")

    assert compare(extensions=["pdf"]) == 120
    assert compare(extensions=["pdf"], largest=1) is None
    assert compare(category="photo", latest=5) is None
    assert compare(extensions=["absent"]) is None
    tools = capabilities.catalog(connected=True, profile=True)
    monkeypatch.setattr(capabilities, "catalog", lambda **_: tools)
    installed = tools["files"]
    for change in (
        {"available": False},
        {"side_effects": ["clear_marks"]},
        {"views": ["list"]},
    ):
        tools["files"] = {**installed, **change}
        assert compare(extensions=["pdf"]) is None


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
    for scan in (data, final["data"]):
        assert datetime.fromisoformat(scan.pop("measured_at")).tzinfo
    assert final["data"] == data


def test_photo_evidence_and_safe_operation_parity(ready, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_SCAN", "photos")
    prefix = ["--json", "--serial=FAKE123", "files"]

    def scan(*args):
        assert main([*prefix, "scan", *args]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    files = scan()["files"]
    assert len(files) == 16
    assert not any("cache" in f["path"] or ".thumbnails" in f["path"] for f in files)
    ids = [f["id"] for f in files]
    assert [f["photo_evidence"] for f in files[:7]] == [
        "camera-name",
        "chat-folder",
        "chat-folder",
        "chat-folder",
        "capture-name",
        "camera-name",
        "screen-folder",
    ]

    def check(category, expected, uncertain, *extra):
        search = scan("--category", category, *extra)
        request = {"serial": "FAKE123", "criteria": search["criteria"], "files": files}
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        assert main([*prefix, "filter"]) == 0
        snapshot = json.loads(capsys.readouterr().out)["data"]
        for key, field, wanted in [
            ("matching", "files", expected),
            ("uncertain", "uncertain", uncertain),
        ]:
            assert snapshot[key] == [f["id"] for f in search[field]] == wanted
            for item in search[field]:
                original = files[ids.index(item["id"])]
                assert item.get("photo_evidence") == original.get("photo_evidence")
        return search

    unknown = ids[7:13]
    check("photo", ids[:6], unknown)
    check("camera-photo", [ids[0], ids[5]], [ids[9]])
    check("chat-photo", ids[1:4], ids[10:12])
    check("photo", [ids[2]], [], "--source", "whatsapp-business")
    check("image", ids[:13], [])
    check("media", ids[:15], [])
    check("image", ids[:7], unknown, "--review-media")
    check("media", ids[:7] + ids[13:15], unknown, "--review-media")
    check("photo-or-screenshot", ids[:7], unknown)
    dated = check("camera-photo", [ids[0]], [ids[5], ids[9]], "--latest", "1")
    assert dated["uncertain"][0]["date"]["day"] is None


def test_zero_alternatives_use_scan_identities_and_ranking(ready, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_SCAN", "formats")
    args = ["--json", "--serial=FAKE123", "files"]

    def invoke(*command):
        assert main([*args, *command]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    files = invoke("scan")["files"]
    result = invoke(
        "scan", "--extension", "pdf", "--min-bytes", "121", "--largest", "1"
    )
    assert result["count"] == 0
    assert result["criteria"]["min_bytes"] == 121
    request = {
        "serial": "FAKE123",
        "files": [*files, files[0]],
        "criteria": result["criteria"],
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
    assert invoke("filter")["alternatives"] == result["alternatives"]
    assert result["alternatives"][0]["relax"] == "size"
    assert result["alternatives"][0]["count"] == 1
    for option in result["alternatives"]:
        request["criteria"] = option["criteria"]
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        assert invoke("filter")["count"] == option["count"]


def test_zero_with_gaps_retains_access_reason(ready, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_SCAN", "partial")
    args = ["--json", "--serial=FAKE123", "files", "scan", "--extension", "pdf"]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)["data"]
    assert result["count"] == 0 and result["status"] == "partial"
    assert result["gap_reasons"] == {"/sdcard/Restricted": "permission"}
    assert main([*args, "--stream"]) == 0
    final = json.loads(capsys.readouterr().out)
    assert final["event"] == "final"
    assert final["data"]["gap_reasons"] == result["gap_reasons"]
    assert final["data"]["alternatives"] == result["alternatives"]
