"""Selection edits use scan evidence and never reach adb."""

import io
import json
import sys

import pytest

from fakes import FakePhone
from mobopt import combined, deletion, transfer
from mobopt.android import browser, file_dates
from mobopt.android.file_filters import Criteria
from mobopt.assistant import proposals
from mobopt.cli import main
from mobopt.errors import OptimizerError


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


def test_removal_keeps_exact_manual_choices_and_exclusions(scan, monkeypatch, capsys):
    a, b, c, _ = scan

    def select(action, state=None, **extra):
        return run(action, monkeypatch, capsys, state, **extra)

    initial = select("select-matching", files=[a, b], scan_status="complete")
    marked = select("mark", initial, files=[b], id=b["id"])
    excluded = select("unmark", marked, id=a["id"])
    copied = select("add-matching", excluded, files=scan[:3], scan_status="complete")
    assert copied["needs_review"] == [c["id"]]
    phone = FakePhone()
    forged = dict(copied, needs_review=[])
    with pytest.raises(OptimizerError, match="for-removal"):
        transfer.preview(phone, forged, "move")
    with pytest.raises(OptimizerError, match="for-removal"):
        deletion.preview(phone, forged, None)
    with pytest.raises(OptimizerError, match="for-removal"):
        combined.combine(phone.serial, {"selection": forged}, "move", "screenshot")
    assert not phone.commands
    safe = select("for-removal", copied)
    assert [file["id"] for file in safe["files"]] == safe["manual"] == [b["id"]]
    assert safe["excluded"] == [a["id"]] and safe["set_aside"] == [c["id"]]
    assert (safe["count"], safe["bytes"]) == (1, 20)
    assert select("undo", safe)["needs_review"] == [c["id"]]
    approved_file = select("mark", safe, files=[c], id=c["id"])
    assert approved_file["set_aside"] == []
    assert (approved_file["count"], approved_file["bytes"]) == (2, 50)
    assert sorted(approved_file["manual"]) == sorted([b["id"], c["id"]])
    assert not approved_file["needs_review"]
    replacement = select(
        "select-matching",
        approved_file,
        files=[dict(c, modified=c["modified"] + 1)],
        scan_status="complete",
    )
    assert not replacement["manual"]
    assert replacement["needs_review"] == [c["id"]]
    assert select("for-removal", replacement)["count"] == 0


def test_capture_evidence_survives_review_only_for_its_version(
    scan, monkeypatch, capsys
):
    path = "/sdcard/DCIM/Camera/Other.jpg"
    stamp = 1780272000000
    image = dict(
        scan[0],
        id=browser.file_id("FAKE123", path),
        path=path,
        captured_ms=stamp,
        captured=file_dates.local_day(stamp // 1000),
    )
    state = run(
        "select-matching", monkeypatch, capsys, files=[image], scan_status="complete"
    )
    assert not state["needs_review"]
    assert run("for-removal", monkeypatch, capsys, state)["count"] == 1
    replacement = dict(image, modified=1, captured=None, captured_ms=None)
    state = run(
        "select-matching",
        monkeypatch,
        capsys,
        state,
        files=[replacement],
        scan_status="complete",
    )
    assert state["needs_review"] == [image["id"]]


@pytest.mark.parametrize("verb", ["Sposta", "Elimina"])
def test_ranked_removal_does_not_substitute_lower_ranked_images(
    verb, monkeypatch, capsys
):
    lines = [
        "10\t1780272000\t/sdcard/DCIM/Camera/IMG_20260501.jpg",
        "30\t1780272000\t/sdcard/Pictures/unknown.png",
        "20\t1780272000\t/sdcard/DCIM/Camera/IMG_20260502.jpg",
        "done:0:/sdcard/",
    ]
    monkeypatch.setattr(browser, "scan_lines", lambda _: iter(lines))
    device = browser.Device("FAKE123")

    def criteria(action):
        proposal = proposals.local(f"{action} le 2 immagini più grandi", Criteria(), 0)
        return Criteria(**proposal["proposal"]["criteria"])

    copied = browser.scan(device, criteria=criteria("Copia")).data
    unknown, safe = copied["files"]
    assert copied["bytes"] == 50 and unknown["path"].endswith("unknown.png")
    direct = browser.scan(device, criteria=criteria(verb)).data
    assert direct["files"] == [safe] and direct["uncertain"] == [unknown]
    request = dict(
        serial=device.serial,
        criteria=criteria(verb).report(),
        files=browser.scan(device).data["files"],
    )
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
    assert main(["--serial", device.serial, "--json", "files", "filter"]) == 0
    filtered = json.loads(capsys.readouterr().out)["data"]
    assert filtered["matching"] == [safe["id"]]
    assert filtered["uncertain"] == [unknown["id"]]
    marked = run(
        "select-matching",
        monkeypatch,
        capsys,
        files=copied["files"],
        scan_status="complete",
    )
    reviewed = run("for-removal", monkeypatch, capsys, marked)
    assert [file["id"] for file in reviewed["files"]] == filtered["matching"]
    assert reviewed["bytes"] == direct["bytes"] == filtered["bytes"] == 20
    assert reviewed["count"] == direct["count"] == filtered["count"] == 1
