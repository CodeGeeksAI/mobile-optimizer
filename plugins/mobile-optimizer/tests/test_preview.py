"""Local previews against two simulated phone libraries."""

import base64
import io
import json
import os
import subprocess
import sys

import pytest
from fakes import FIXTURES, PREVIEW_PHOTO, preview_png
from mobopt.android.browser import file_id
from mobopt.cli import main


@pytest.fixture
def scan(monkeypatch, capsys):
    monkeypatch.setenv(
        "PATH", str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"]
    )
    monkeypatch.setenv("FAKE_ADB_STATE", "pair")
    monkeypatch.setenv("FAKE_SCAN", "preview")

    def one(serial):
        assert main(["--json", "--serial", serial, "files", "scan"]) == 0
        return json.loads(capsys.readouterr().out)["data"]["files"][0]

    return one


def test_exact_photo_is_local_and_bound_to_phone(
    scan, monkeypatch, capsys, optimizer_home
):
    def show(serial, file, code=0):
        payload = dict(serial=serial, file=file)
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        assert main(["--json", "--serial", serial, "files", "preview"]) == code
        output = capsys.readouterr()
        return json.loads(output.out)["data"] if code == 0 else output.err

    a, b = scan("FAKE123"), scan("FAKE456")
    assert a["id"] != b["id"] and a["path"] == b["path"] == PREVIEW_PHOTO
    for serial, item in (("FAKE123", a), ("FAKE456", b)):
        result = show(serial, item)
        assert (result["status"], result["mime"], result["id"]) == (
            "ready",
            "image/png",
            item["id"],
        )
        assert base64.b64decode(result["content"]) == preview_png(serial)
    assert "this phone" in show("FAKE456", a, 2)
    assert show("FAKE123", dict(a, size=a["size"] + 1))["status"] == "changed"
    path = "/sdcard/DCIM/cache/hidden.png"
    assert "this phone" in show(
        "FAKE123", dict(a, path=path, id=file_id("FAKE123", path)), 2
    )
    assert not optimizer_home.exists() or not list(optimizer_home.iterdir())


def test_cancelled_read_closes_with_no_preview_bytes(scan, monkeypatch):
    file = scan("FAKE123")
    monkeypatch.setenv("FAKE_SCAN", "preview-blocked")
    script = FIXTURES.parents[1] / "scripts" / "mobile_optimizer.py"
    args = [
        sys.executable,
        str(script),
        "--json",
        "--serial=FAKE123",
        "files",
        "preview",
        "--cancel-on-eof",
    ]
    payload = (json.dumps(dict(serial="FAKE123", file=file)) + "\n").encode()
    with subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as process:
        output, _ = process.communicate(payload, timeout=5)
    assert json.loads(output)["data"] == {
        "serial": "FAKE123",
        "id": file["id"],
        "status": "cancelled",
    }


def test_read_only_audio_pdf_and_unsupported_content(scan, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_SCAN", "preview-media")
    serial = "FAKE123"
    assert main(["--json", "--serial", serial, "files", "scan"]) == 0
    files = json.loads(capsys.readouterr().out)["data"]["files"]
    cases = {
        "/sdcard/Download/Pages.pdf": (
            "pdf",
            "application/pdf",
            "preview-two-pages.pdf",
        ),
        "/sdcard/Movies/Colors.mp4": ("media", "video/mp4", "preview-colors.mp4"),
        "/sdcard/Music/Tone.wav": ("media", "audio/wav", "preview-note.wav"),
        "/sdcard/Music/Invalid.wav": ("media", None, None),
    }
    for file in files:
        if file["path"] not in cases:
            continue
        kind, mime, filename = cases.pop(file["path"])
        payload = dict(serial=serial, file=file, kind=kind)
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        assert main(["--json", "--serial", serial, "files", "preview"]) == 0
        data = json.loads(capsys.readouterr().out)["data"]
        if mime:
            assert data["status"] == "ready" and data["mime"] == mime
            assert (
                base64.b64decode(data["content"]) == (FIXTURES / filename).read_bytes()
            )
        else:
            assert data["status"] == "unsupported" and "content" not in data
    assert not cases
