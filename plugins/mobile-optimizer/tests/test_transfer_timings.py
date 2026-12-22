"""Simulated time only. Exercise the CLI without opting into live events."""

import json

import pytest

from mobopt import activity, runlog, transfer_plan, transfer_timings
from mobopt.android import offload, transfer
from test_transfer import DOCUMENT, PHOTO, plan, resume, run

pytest_plugins = ["test_transfer"]


@pytest.fixture
def advance(monkeypatch):
    now = 0

    def wait(seconds):
        nonlocal now
        now += seconds * 1_000_000_000

    monkeypatch.setattr(transfer_timings, "monotonic_ns", lambda: now)
    return wait


def summaries(phone):
    entries = activity.report(phone.serial).data["entries"]
    return [entry["timings"] for entry in entries if "timings" in entry]


def test_transfer_clock_after_pause_and_retry(
    cli, phone, archive, advance, monkeypatch
):
    pull = phone.pull
    attempts = []

    def flaky(path, *args, **kwargs):
        attempts.append(path)
        advance(5)
        if attempts == [PHOTO, DOCUMENT]:
            raise OSError()
        pull(path, *args, **kwargs)

    monkeypatch.setattr(transfer, "metadata", delayed(transfer.metadata, advance, 1))
    monkeypatch.setattr(phone, "pull", flaky)
    preview = plan(cli, phone, archive)
    assert preview["timings"]["execution_us"] == {}
    assert preview["timings"]["preview_us"]["source"] > 0
    advance(3600)
    paused = run(cli, preview)
    assert paused["status"] == "paused"
    assert paused["timings"]["execution_us"]["copy"] == 10_000_000
    assert summaries(phone) == [paused["timings"]]
    advance(86400)
    reviewed = resume(cli, preview, confirm=False)
    assert reviewed["timings"]["execution_us"] == paused["timings"]["execution_us"]
    advance(3600)
    result = resume(cli, preview)
    assert attempts == [PHOTO, DOCUMENT, DOCUMENT]
    assert [row["done"] for row in result["progress"]] == [2]
    totals = result["timings"]
    assert totals["preview_us"] == reviewed["timings"]["preview_us"]
    assert totals["execution_us"]["copy"] == 15_000_000
    assert set(totals["execution_us"]) == {
        "source",
        "destination",
        "copy",
        "sync",
        "verify",
        "publish",
    }
    assert sum(sum(row.values()) for row in totals.values()) < 50_000_000
    assert summaries(phone) == [totals]
    assert len(activity.report(phone.serial).data["entries"]) == 2
    assert not any(
        word in json.dumps(totals)
        for word in (phone.serial, PHOTO, DOCUMENT, str(archive))
    )
    run(cli, preview, code=2)
    assert summaries(phone) == [totals]


def delayed(call, advance, seconds):
    def invoke(*args, **kwargs):
        advance(seconds)
        return call(*args, **kwargs)

    return invoke


def test_transfer_failed_first_pull_has_no_file_or_cursor(
    cli, phone, archive, advance, monkeypatch
):
    preview = plan(cli, phone, archive, "move")

    def unplug(*args, **kwargs):
        advance(3)
        raise OSError()

    with monkeypatch.context() as patch:
        patch.setattr(phone, "pull", unplug)
        paused = run(cli, preview)
    assert not runlog.read_journal()
    assert cli("pending")["jobs"][0]["done"] == 0
    assert summaries(phone) == [paused["timings"]]
    assert paused["timings"]["execution_us"]["copy"] == 3_000_000
    assert "remove" not in paused["timings"]["execution_us"]
    assert "sync" not in paused["timings"]["execution_us"]
    advance(86400)
    final = resume(cli, preview)
    assert final["timings"]["execution_us"]["copy"] == 3_000_000
    assert "remove" in final["timings"]["execution_us"]
    assert summaries(phone) == [final["timings"]]
    assert not phone.files


def test_transfer_timing_checkpoint_failure_does_not_repeat_removal(
    cli, phone, archive, advance, monkeypatch
):
    save = transfer_plan.write_json

    def write(path, data):
        if path.name == "timings.json":
            raise OSError()
        return save(path, data)

    monkeypatch.setattr(transfer_plan, "write_json", write)
    monkeypatch.setattr(phone, "pull", delayed(phone.pull, advance, 2))
    preview = plan(cli, phone, archive, "move")
    with monkeypatch.context() as patch:

        def crash(*args):
            raise SystemExit

        patch.setattr("mobopt.transfer_job.Job.finish_item", crash)
        with pytest.raises(SystemExit):
            run(cli, preview)
    assert len(runlog.read_journal()) == 1
    assert PHOTO not in phone.files
    final = resume(cli, preview)
    assert final["status"] == "complete"
    assert final["timings"]["execution_us"]["copy"] == 4_000_000
    assert sum("then echo removed" in c and PHOTO in c for c in phone.commands) == 1
    assert summaries(phone) == [final["timings"]]


def test_offload_independent_runs_search_and_direct_write(
    phone, archive, advance, monkeypatch
):
    transfer_plan.duplicate_search(True, confirm=True)
    monkeypatch.setattr(phone, "pull", delayed(phone.pull, advance, 9))
    monkeypatch.setattr(transfer, "publish", delayed(transfer.publish, advance, 1))
    monkeypatch.setattr(
        transfer, "local_sha256", delayed(transfer.local_sha256, advance, 2)
    )
    preview = offload.plan(phone, str(archive), "all", None, 0, offload.DEFAULT_ROOTS)
    advance(3600)
    first = offload.run(phone, preview.data["plan"], True, True).data["timings"]
    assert first["preview_us"] == preview.data["timings"]["preview_us"]
    assert "search" in first["execution_us"] and "search" in first["preview_us"]
    assert sum(first["execution_us"].values()) == 14_000_000
    assert first["execution_us"]["copy"] == 9_000_000
    assert first["execution_us"]["publish"] == 1_000_000
    assert first["execution_us"]["verify"] == 4_000_000
    assert "remove" not in first["execution_us"]
    second = offload.run(phone, preview.data["plan"], False, True).data["timings"]
    assert "copy" not in second["execution_us"]
    assert "remove" in second["execution_us"]
    assert summaries(phone) == [second, first]


def test_transfer_legacy_and_foreign_fields_are_not_timing_labels(phone):
    runlog.record(phone.serial, "copy", "old", None)
    runlog.record(
        phone.serial,
        "offload",
        "old",
        None,
        timings={
            "execution_us": {PHOTO: 10, "sync": phone.serial, "verify": -3, "copy": 80},
            "label": DOCUMENT,
        },
    )
    assert summaries(phone) == [
        {"preview_us": {}, "execution_us": {"copy": 80}},
        {"preview_us": {}, "execution_us": {}},
    ]


def test_transfer_preflight_failure_and_stop_before_first_file(
    cli, phone, archive, advance, monkeypatch
):
    preview = plan(cli, phone, archive)
    unplugged = archive.rename(archive.with_name("unplugged"))
    monkeypatch.setattr(
        transfer_plan, "capacity", delayed(transfer_plan.capacity, advance, 3)
    )
    run(cli, preview, code=2)
    assert not runlog.read_journal()
    [failure] = activity.report(phone.serial).data["entries"]
    assert failure["status"] == "failed"
    assert failure["timings"]["execution_us"] == {"destination": 3_000_000}
    unplugged.rename(archive)
    cli("stop", "--mode", "copy", "--plan", preview["plan"], "--confirm")
    stopped = run(cli, preview)
    assert stopped["cause"] == "stopped"
    assert summaries(phone) == [stopped["timings"]]
    advance(3600)
    final = resume(cli, preview)
    assert final["timings"]["execution_us"]["destination"] == 9_000_000
    assert summaries(phone) == [final["timings"]]
