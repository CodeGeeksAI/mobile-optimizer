"""Selection edits use scan evidence and never reach adb."""

import io
import json
import sys

import pytest

from mobopt.android import browser
from mobopt.cli import main


@pytest.fixture
def scan(monkeypatch, capsys):
    lines = [
        "10\t1780272000\t/sdcard/DCIM/June.jpg",
        "20\t1782864000\t/sdcard/DCIM/July.jpg",
        "30\t1785542400\t/sdcard/DCIM/August.jpg",
        "40\t1785542400\t/sdcard/DCIM/Late.jpg",
        "done:0:/sdcard/",
    ]
    monkeypatch.setattr(browser, "scan_lines", lambda _: iter(lines))
    report = browser.scan(browser.Device("FAKE123"))

    def no_device(*_):
        pytest.fail("selection accessed the phone")

    monkeypatch.setattr(browser, "scan_lines", no_device)
    monkeypatch.setattr("mobopt.file_scan.select_device", no_device)
    return report.data["files"]


def run(action, monkeypatch, capsys, selection=None, code=0, **extra):
    payload = dict(serial="FAKE123", action=action, selection=selection, **extra)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert main(["--json", "--serial", "FAKE123", "files", "select"]) == code
    output = capsys.readouterr()
    return json.loads(output.out)["data"] if code == 0 else output.err


def test_progressive_selection_and_undo(scan, monkeypatch, capsys):
    june, july, august, late = scan

    def select(action, selection=None, **extra):
        return run(action, monkeypatch, capsys, selection, **extra)

    bulk = select(
        "select-matching", files=[june, july, august, june], scan_status="scanning"
    )
    assert bulk["scope"] == {"count": 3, "status": "scanning"}
    assert bulk["matching"] == {"count": 3, "bytes": 60, "status": "scanning"}
    assert (bulk["count"], bulk["bytes"]) == (3, 60)
    manual = select("unmark", bulk, id=june["id"])
    assert manual["excluded"] == [june["id"]]
    narrow = select(
        "narrow", manual, files=[august, june, late], scan_status="complete"
    )
    assert [file["id"] for file in narrow["files"]] == [august["id"]]
    assert (narrow["count"], narrow["bytes"]) == (1, 30)
    restored = select("undo", narrow)
    assert restored["files"] == manual["files"]
    assert restored["previous"] is None
    assert restored["excluded"] == [june["id"]]
    assert restored["scope"] == bulk["scope"]
    rescoped = select(
        "select-matching", restored, files=[june, late, august], scan_status="complete"
    )
    assert [file["id"] for file in rescoped["files"]] == [late["id"], august["id"]]
    cleared = select("clear", rescoped)
    assert (cleared["files"], cleared["count"], cleared["bytes"]) == ([], 0, 0)
    assert select("undo", cleared)["files"] == rescoped["files"]
    marked = select("mark", cleared, files=[june], id=june["id"])
    assert marked["files"] == [
        {key: june[key] for key in ("id", "path", "size", "modified")}
    ]


def test_explicit_addition_keeps_exclusions_and_deduplicates(scan, monkeypatch, capsys):
    june, july, august, late = scan

    def select(action, selection=None, **extra):
        return run(action, monkeypatch, capsys, selection, **extra)

    original = select("select-matching", files=scan[:3], scan_status="complete")
    manual = select("unmark", original, id=july["id"])
    added = select(
        "add-matching", manual, files=[july, august, late], scan_status="complete"
    )
    assert [file["id"] for file in added["files"]] == [
        june["id"],
        august["id"],
        late["id"],
    ]
    assert added["excluded"] == [july["id"]]
    assert (added["count"], added["bytes"]) == (3, 80)
    assert select("undo", added)["files"] == manual["files"]
    changed = select(
        "narrow", manual, files=[dict(june, size=1), august], scan_status="complete"
    )
    assert changed["count"] == 1 and changed["files"][0]["id"] == august["id"]


@pytest.mark.parametrize("status", ["failed", "cancelled"])
def test_no_bulk_edit_from_an_incomplete_scan(scan, monkeypatch, capsys, status):
    for action in ("select-matching", "narrow", "add-matching"):
        error = run(action, monkeypatch, capsys, files=scan, scan_status=status, code=2)
        assert "active or completed scan" in error


def test_selection_refuses_mismatched_phone_and_identity(scan, monkeypatch, capsys):
    file = scan[0]
    wrong_path = dict(file, path="/sdcard/DCIM/Replaced.jpg")
    wrong = run("mark", monkeypatch, capsys, files=[wrong_path], id=file["id"], code=2)
    assert "this phone's scan" in wrong
    wrong = run("show", monkeypatch, capsys, {"serial": "FAKE456", "files": []}, code=2)
    assert "active phone's selection" in wrong
