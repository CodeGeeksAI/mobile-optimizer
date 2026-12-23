"""Offload shares the reviewed search policy and copy proofs with transfers."""

import json
import os
from pathlib import Path

import pytest

from fakes import FakePhone
from mobopt import cli, plans, sessions, transfer_plan
from mobopt.android import offload, transfer
from mobopt.errors import OptimizerError
from test_changes import PHOTO, offload_plan

TARGET = Path("2019/03") / Path(PHOTO).name
CONTENT = b"abc"


def rows(data):
    return [line.split("\t") for line in Path(data["report"]).read_text().splitlines()]


@pytest.mark.parametrize("keep", [True, False])
@pytest.mark.parametrize("search", [False, True])
def test_offload_walks_only_for_opted_in_plans(tmp_path, monkeypatch, keep, search):
    archive = tmp_path / "archive"
    renamed = archive.joinpath(*(["unrelated"] * 30), "renamed.jpg")
    renamed.parent.mkdir(parents=True)
    renamed.write_bytes(CONTENT)
    phone = FakePhone({PHOTO: CONTENT})
    walks = []
    walk = os.walk

    def counted(path):
        walks.append(path)
        return walk(path)

    monkeypatch.setattr(os, "walk", counted)
    if search:
        transfer_plan.duplicate_search(True, confirm=True)
    plan, report = offload_plan(phone, archive)
    assert report.data["duplicate_search"] is search
    assert len(phone.sent("find ")) == len(offload.DEFAULT_ROOTS)
    assert len(phone.sent("sha256sum ")) == 1
    assert report.tables[0].rows == [["2019", 1, 3] + ([1] if search else [])]
    assert ("same-size" in str(report).lower()) is search
    assert walks == ([archive] if search else [])
    transfer_plan.duplicate_search(not search, confirm=True)
    dry = offload.run(phone, plan, keep, confirm=False)
    assert dry.data["duplicate_search"] is search
    assert phone.files == {PHOTO: CONTENT} and not (archive / TARGET).exists()
    result = offload.run(phone, plan, keep, confirm=True)
    assert walks == ([archive, archive] if search else [])
    assert result.data["duplicate_search"] is search
    expected = renamed if search else archive / TARGET
    status = offload.ALREADY_ARCHIVED if search else offload.COPIED
    assert rows(result.data) == [[status, "3", PHOTO, str(expected)]]
    assert expected.read_bytes() == CONTENT
    assert (archive / TARGET).exists() is not search
    assert phone.files == ({PHOTO: CONTENT} if keep else {})


@pytest.mark.parametrize("search", [True, False])
@pytest.mark.parametrize("exact", [CONTENT, b"xyz"])
def test_offload_exact_name_takes_priority_even_when_full(
    tmp_path, monkeypatch, search, exact
):
    phone = FakePhone({PHOTO: CONTENT})
    transfer_plan.duplicate_search(search, confirm=True)
    (tmp_path / "renamed.jpg").write_bytes(CONTENT)
    plan, _ = offload_plan(phone, tmp_path)
    target = tmp_path / TARGET
    target.parent.mkdir(parents=True)
    target.write_bytes(exact)
    monkeypatch.setattr(transfer_plan, "available", lambda _: 0)
    result = offload.run(phone, plan, False, True)
    identical = exact == CONTENT
    outcome = offload.ALREADY_ARCHIVED if identical else offload.KEPT_NAME_TAKEN
    assert rows(result.data) == [[outcome, "3", PHOTO, str(target)]]
    assert (PHOTO in phone.files) is not identical
    assert target.read_bytes() == exact


def test_offload_equal_size_hint_is_not_proof(tmp_path):
    transfer_plan.duplicate_search(True, confirm=True)
    (tmp_path / "renamed.jpg").write_bytes(b"xyz")
    phone = FakePhone({PHOTO: CONTENT})
    plan, report = offload_plan(phone, tmp_path)
    assert report.tables[0].rows == [["2019", 1, 3, 1]]
    result = offload.run(phone, plan, True, True)
    assert rows(result.data) == [[offload.COPIED, "3", PHOTO, str(tmp_path / TARGET)]]
    assert (tmp_path / TARGET).read_bytes() == CONTENT
    assert phone.files[PHOTO] == CONTENT


def test_offload_equal_content_keeps_both_paths_and_detects_collisions(tmp_path):
    second = "/sdcard/Pictures/20190315.jpg"
    same_name = "/sdcard/Pictures/" + Path(PHOTO).name
    first = "/sdcard/Pictures/20190316.jpg"
    phone = FakePhone(
        {PHOTO: CONTENT, same_name: b"xyz", first: CONTENT, second: CONTENT}
    )
    plan, _ = offload_plan(phone, tmp_path)
    result = offload.run(phone, plan, False, True)
    assert {row[2]: row[0] for row in rows(result.data)} == {
        PHOTO: offload.KEPT_NAME_TAKEN,
        same_name: offload.KEPT_NAME_TAKEN,
        first: offload.COPIED,
        second: offload.COPIED,
    }
    assert set(phone.files) == {PHOTO, same_name}
    assert not (tmp_path / TARGET).exists()
    for path in (first, second):
        assert (tmp_path / TARGET.parent / Path(path).name).read_bytes() == CONTENT


@pytest.mark.parametrize("mutation", ["source", "archive", "competing-writer", "pull"])
def test_offload_rechecks_files_before_removal(tmp_path, monkeypatch, mutation):
    phone = FakePhone({PHOTO: CONTENT})
    plan, _ = offload_plan(phone, tmp_path)
    target = tmp_path / TARGET
    publish = transfer.publish
    remove = transfer.remove_verified

    if mutation == "source":
        phone.files[PHOTO] = b"xyz"
    elif mutation == "archive":

        def replace_before_removal(*args):
            target.write_bytes(b"xyz")
            return remove(*args)

        monkeypatch.setattr(transfer, "remove_verified", replace_before_removal)
    elif mutation == "competing-writer":

        def race(partial, path):
            path.write_bytes(b"xyz")
            publish(partial, path)

        monkeypatch.setattr(transfer, "publish", race)
    else:

        def fail(*args, **kwargs):
            raise OSError("no space")

        monkeypatch.setattr(phone, "pull", fail)
    result = offload.run(phone, plan, False, True)
    assert rows(result.data)[0][0].startswith("KEPT-")
    assert PHOTO in phone.files
    assert not any("&& rm -f" in command for command in phone.commands)
    if mutation in {"archive", "competing-writer"}:
        assert target.read_bytes() == b"xyz"
    else:
        assert not target.exists()


def test_offload_new_review_needed_for_replaced_destination_or_changed_plan(tmp_path):
    phone = FakePhone({PHOTO: CONTENT})
    archive = tmp_path / "archive"
    archive.mkdir()
    plan, _ = offload_plan(phone, archive)
    archive.rename(tmp_path / "old")
    archive.mkdir()
    with pytest.raises(OptimizerError, match="reconnect"):
        offload.run(phone, plan, False, True)
    data = json.loads(Path(plan).read_text())
    data["duplicate_search"] = True
    Path(plan).write_text(json.dumps(data))
    legacy = plans.save_plan(
        phone.serial, "offload", dict(destination=str(archive), items=[])
    )
    for path in (legacy, plan):
        with pytest.raises(OptimizerError, match="run offload plan again"):
            offload.run(phone, path, False, True)
    assert phone.files[PHOTO] == CONTENT
    assert not list(archive.iterdir())


@pytest.mark.skipif(os.name != "posix", reason="operator sessions require POSIX")
@pytest.mark.parametrize("search", [True, False])
def test_offload_customer_never_reuses_existing_files(tmp_path, monkeypatch, search):
    transfer_plan.duplicate_search(search, confirm=True)
    monkeypatch.setenv(sessions.VARIABLE, sessions.change("begin")["session"])
    phone = FakePhone({PHOTO: CONTENT, "/sdcard/Pictures/20190315.jpg": CONTENT})
    target = tmp_path / TARGET
    target.parent.mkdir(parents=True)
    target.write_bytes(CONTENT)
    (tmp_path / "renamed.jpg").write_bytes(CONTENT)
    monkeypatch.setattr(os, "walk", lambda *_: pytest.fail("walked customer files"))
    with sessions.lease(phone.serial):
        plan, report = offload_plan(phone, tmp_path)
        assert not report.data["duplicate_search"]
        result = offload.run(phone, plan, False, True)
    assert {row[0] for row in rows(result.data)} == {
        offload.KEPT_NAME_TAKEN,
        offload.COPIED,
    }
    assert phone.files == {PHOTO: CONTENT}
    assert (target.parent / "20190315.jpg").read_bytes() == CONTENT


def test_offload_cli_does_not_replace_a_review_after_setting_change(
    tmp_path, monkeypatch, capsys
):
    phone = FakePhone({PHOTO: CONTENT})
    monkeypatch.setattr(cli, "select_device", lambda _: phone)
    (tmp_path / "renamed.jpg").write_bytes(CONTENT)

    def invoke(*args):
        assert cli.main(["--json", *map(str, args)]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    first = invoke("offload", "plan", "--dest", tmp_path)
    invoke("transfer", "duplicate-search", "--set", "on", "--confirm")
    second = invoke("offload", "plan", "--dest", tmp_path)
    assert first["plan"] != second["plan"]
    assert second["duplicate_search"] and not first["duplicate_search"]
    result = invoke(
        "offload", "run", "--plan", first["plan"], "--keep-on-phone", "--confirm"
    )
    assert rows(result) == [[offload.COPIED, "3", PHOTO, str(tmp_path / TARGET)]]
    assert phone.files == {PHOTO: CONTENT}


def test_offload_layout_uses_shared_preference_and_one_time_override(tmp_path):
    phone = FakePhone({PHOTO: CONTENT})
    folder = transfer_plan.identify(str(tmp_path), mounted=True)
    transfer_plan.default_layout("flat", confirm=True)
    assert offload_plan(phone, tmp_path)[1].data["layout"] == "flat"
    transfer_plan.folder_layout(phone.serial, folder, "original", confirm=True)
    path, report = offload_plan(phone, tmp_path)
    assert report.data["layout"] == "original"
    assert json.loads(Path(path).read_bytes())["items"][0][
        "target"
    ] == PHOTO.removeprefix("/sdcard/")
    flat = offload.plan(
        phone, str(tmp_path), "all", None, 0, offload.DEFAULT_ROOTS, layout="flat"
    )
    result = offload.run(phone, flat.data["plan"], True, True)
    assert rows(result.data)[0][-1] == str(tmp_path / Path(PHOTO).name)
    assert transfer_plan.folder_layout(phone.serial, folder) == "original"
    transfer_plan.folder_layout(phone.serial, folder, "year-month", confirm=True)
    with pytest.raises(OptimizerError, match="review again"):
        offload.run(phone, path, False, True)
    assert phone.files == {PHOTO: CONTENT}
