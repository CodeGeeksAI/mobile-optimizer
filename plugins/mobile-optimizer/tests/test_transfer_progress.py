"""Simulated transfer events, independent of the final JSON report."""

import io
import json
import sys
import threading

import pytest

from fakes import FakePhone
from mobopt import cli, transfer_plan
from test_transfer import DOCUMENT, PHOTO, snapshot


def events(output):
    return [json.loads(line) for line in output.err.splitlines()]


@pytest.fixture
def phone(monkeypatch):
    device = FakePhone({PHOTO: b"picture"})
    monkeypatch.setattr("mobopt.transfer.select_device", lambda serial: device)
    monkeypatch.setattr(cli, "select_device", lambda serial: device)
    return device


@pytest.fixture
def command(phone, monkeypatch):
    def invoke(*args):
        if args[:2] == ("transfer", "plan"):
            source = io.StringIO(json.dumps(snapshot(phone)))
            monkeypatch.setattr(sys, "stdin", source)
        return cli.main(
            ["--serial", phone.serial, "--json", *map(str, args), "--phases"]
        )

    return invoke


def test_blocked_first_pull_does_not_finish_file(
    phone, command, tmp_path, monkeypatch, capsys
):
    assert command("transfer", "plan", "--mode", "copy", "--dest", tmp_path) == 0
    preview = capsys.readouterr()
    assert events(preview)[0]["phase"] == "destination"
    assert all(row["done"] == 0 and not row["plan"] for row in events(preview))
    plan = json.loads(preview.out)["data"]["plan"]
    started, release = threading.Event(), threading.Event()
    pull = phone.pull

    def slow_pull(*args, **kwargs):
        started.set()
        assert release.wait(5)
        pull(*args, **kwargs)

    monkeypatch.setattr(phone, "pull", slow_pull)
    worker = threading.Thread(
        target=command,
        args=("transfer", "run", "--mode", "copy", "--plan", plan, "--confirm"),
    )
    worker.start()
    try:
        assert started.wait(5)
        output = capsys.readouterr()
        assert not output.out
        before = events(output)
        assert before[-1]["phase"] == "copy"
        assert all(row["done"] == 0 and row["plan"] == plan for row in before)
        assert all("item" not in row and row["phase"] != "search" for row in before)
    finally:
        release.set()
        worker.join(5)
    result = capsys.readouterr()
    assert json.loads(result.out)["data"]["status"] == "complete"
    after = events(result)
    assert after[0]["phase"] == "verify" and after[0]["done"] == 0
    assert [row["done"] for row in after if "item" in row] == [1]
    assert all(row.get("phase") != "remove" for row in after)


def test_low_space_search_and_reuse_during_preview_and_move(
    phone, command, tmp_path, monkeypatch, capsys
):
    transfer_plan.duplicate_search(True, confirm=True)
    (tmp_path / "renamed").write_bytes(phone.files[PHOTO])
    usage = transfer_plan.shutil.disk_usage(tmp_path)
    monkeypatch.setattr(
        transfer_plan.shutil, "disk_usage", lambda _: usage._replace(free=0)
    )
    assert command("transfer", "plan", "--mode", "move", "--dest", tmp_path) == 0
    preview = capsys.readouterr()
    assert [row["phase"] for row in events(preview)][-2:] == ["search", "verify"]
    plan = json.loads(preview.out)["data"]["plan"]
    assert (
        command("transfer", "run", "--mode", "move", "--plan", plan, "--confirm") == 0
    )
    output = capsys.readouterr()
    phases = [row["phase"] for row in events(output) if "phase" in row]
    assert "copy" not in phases and phases[-1] == "remove"
    assert events(output)[-1]["item"]["outcome"] == "archived"
    assert not phone.files


def test_resume_reports_existing_cursor(phone, command, tmp_path, monkeypatch, capsys):
    phone.files[DOCUMENT] = b"notes"
    assert command("transfer", "plan", "--mode", "copy", "--dest", tmp_path) == 0
    plan = json.loads(capsys.readouterr().out)["data"]["plan"]
    pull = phone.pull

    def disconnect(path, *args, **kwargs):
        if path == DOCUMENT:
            raise OSError()
        pull(path, *args, **kwargs)

    monkeypatch.setattr(phone, "pull", disconnect)
    args = ("--mode", "copy", "--plan", plan, "--confirm")
    assert command("transfer", "run", *args) == 0
    assert json.loads(capsys.readouterr().out)["data"]["status"] == "paused"
    monkeypatch.setattr(phone, "pull", pull)
    assert command("transfer", "resume", *args) == 0
    output = capsys.readouterr()
    assert all(row["done"] == 1 for row in events(output) if "phase" in row)
    assert [row["done"] for row in events(output) if "item" in row] == [2]


@pytest.mark.parametrize("search", [True, False])
@pytest.mark.parametrize("keep", [True, False])
def test_offload_phase_events(phone, command, tmp_path, capsys, search, keep):
    transfer_plan.duplicate_search(search, confirm=True)
    (tmp_path / "renamed").write_bytes(phone.files[PHOTO])
    assert command("offload", "plan", "--dest", tmp_path) == 0
    preview = capsys.readouterr()
    first = events(preview)[0]
    assert first["phase"] == "destination" and first["count"] is None
    assert any(row["phase"] == "search" for row in events(preview)) is search
    plan = json.loads(preview.out)["data"]["plan"]
    options = ["--keep-on-phone"] if keep else []
    assert command("offload", "run", "--plan", plan, "--confirm", *options) == 0
    output = capsys.readouterr()
    phases = [row["phase"] for row in events(output) if "phase" in row]
    assert phases[0] == "destination" and "verify" in phases
    assert ("search" in phases) is search
    assert ("copy" in phases) is not search
    assert ("remove" in phases) is not keep
    assert events(output)[-1]["done"] == 1
    assert PHOTO not in output.err and plan not in output.err
    assert json.loads(output.out)["data"]["keep_on_phone"] is keep
