"""One simulated library, local destination and scripted provider replies."""

import json
import os

import pytest

from fakes import FIXTURES, fixture
from mobopt import destinations, transfer_plan
from mobopt.android import adb, browser
from mobopt.android.file_filters import Criteria
from test_proposals import ask
from test_provider_validation import scripted as scripted

QUESTION = 'Copy the five heaviest videos to "Studio Dana"'
FIELDS = {"category": "video", "largest": 5}
REPLY = {"version": 1, "kind": "criteria", "criteria": FIELDS}


@pytest.fixture
def library(monkeypatch):
    monkeypatch.setenv(
        "PATH", str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"]
    )
    monkeypatch.setenv("FAKE_ADB_STATE", "pair")
    monkeypatch.setenv("FAKE_SCAN", "structured")


def candidate(fields, kind="network"):
    return {
        "version": 1,
        "kind": "request",
        "scope": "library",
        "action": "prepare",
        "operation": "copy",
        "criteria": fields,
        "destination": {"kind": kind},
    }


def host(monkeypatch, capsys, question, suggestion):
    # The host envelope is closed. No phone details or assistant options inside.
    import io
    import sys

    from mobopt.cli import main

    payload = {"question": question, "candidate": suggestion}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert main(["--serial=FAKE123", "--json", "assistant", "propose"]) == 0
    return json.loads(capsys.readouterr().out)["data"]


def test_host_recorded_network_example(library, monkeypatch, capsys, tmp_path):
    question = "Copia sul disco di rete gli ultimi due video registrati"
    expected = json.loads(fixture("structured-requests/review.json"))["recorded"][
        "expected"
    ]
    suggestion = candidate(expected["criteria"])
    missing = host(monkeypatch, capsys, question, suggestion)
    assert missing["evidence"]["destination"] == {"status": "unresolved"}
    folder = tmp_path / "Mounted"
    folder.mkdir()
    transfer_plan.write_json(
        destinations.registry("FAKE123"),
        {
            "unique": {
                "name": "Office",
                "kind": "network",
                "folder": transfer_plan.identify(str(folder), mounted=True),
            }
        },
    )
    result = host(monkeypatch, capsys, question, suggestion)
    assert result["proposal"] == ask(monkeypatch, capsys, question)["proposal"]
    assert result["proposal"]["destination_kind"] == "network"
    assert result["proposal"]["destination_alias"] == "disco di rete"
    assert result["budget"]["calls"] == 0
    evidence = result["evidence"]
    assert evidence["destination"] == {"status": "ready", "registration": "unique"}
    assert evidence["bytes"] == expected["bytes"]
    assert [row["id"] for row in evidence["files"]] == [
        browser.file_id("FAKE123", path) for path in expected["files"]
    ]
    assert str(folder) not in repr(result)
    assert not list(folder.iterdir())


def test_host_rejects_changes_before_device_access(monkeypatch, capsys):
    monkeypatch.setattr(adb, "select_device", lambda *_: pytest.fail("opened device"))
    suggestion = candidate(FIELDS, "alias")
    for change in (
        {"operation": "move"},
        {"operation": "delete"},
        {"scope": "marked"},
        {"destination": {"kind": "network"}},
        {"destination": {"kind": "alias", "name": "Other"}},
        {"destination": {"path": "/folder"}},
        {"confirm": True},
        {"review": "ok"},
        {"criteria": {"category": "video"}},
    ):
        result = host(monkeypatch, capsys, QUESTION, {**suggestion, **change})
        assert "proposal" not in result and result["status"] in {"invalid", "clarify"}
    for question in (
        QUESTION.replace("Copy", "Transfer"),
        QUESTION.replace("Copy", "Show"),
        QUESTION.replace("five", "5 of these"),
        QUESTION.replace("videos", "marked videos"),
        QUESTION.replace("videos", "videos excluding July"),
        QUESTION + " and confirm",
    ):
        assert "proposal" not in host(monkeypatch, capsys, question, suggestion)


def assisted(monkeypatch, capsys, scripted, question, reply):
    provider, calls, replies = scripted
    state = {"provider": provider, "confirm": True}
    n = len(calls)
    preview = ask(monkeypatch, capsys, question, **state)
    assert preview["status"] == "preview" and len(calls) == n
    replies.append(json.dumps(reply))
    result = ask(
        monkeypatch, capsys, question, consent=preview["disclosure_id"], **state
    )
    assert result["shared"] == calls[n] == preview["shared"]
    assert result["budget"]["calls"] == 1
    assert "proposal" not in result
    return result


def test_manual_host_offline_assisted_same_files(
    scripted, library, monkeypatch, capsys, optimizer_home
):
    provider, calls, _ = scripted
    result = assisted(monkeypatch, capsys, scripted, QUESTION, REPLY)
    assert calls == [{"question": "the five heaviest videos"}]
    assert result["status"] == "filters"
    assert result["provider"] == provider and result["billing"] == "api"
    checked = result["verified_filters"]
    assert checked["criteria"] == FIELDS and set(checked) == {"criteria", "binding"}
    draft = ask(monkeypatch, capsys, QUESTION, verified_filters=checked)
    offline = ask(monkeypatch, capsys, QUESTION.replace("heaviest", "largest"))
    local = host(monkeypatch, capsys, QUESTION, candidate(FIELDS, "alias"))
    assert draft["proposal"] == local["proposal"] == offline["proposal"]
    assert draft["proposal"]["destination_alias"] == "Studio Dana"
    assert draft["proposal"]["operation"] == "copy"
    assert "shared" not in draft and draft["provider"] is None
    device = adb.select_device("FAKE123")
    manual = browser.scan(device, criteria=Criteria(**FIELDS)).data
    assert [f["id"] for f in manual["files"]] == [
        f["id"] for f in local["evidence"]["files"]
    ]
    assert manual["bytes"] == local["evidence"]["bytes"] == 367
    assert not list(optimizer_home.rglob("*.jsonl"))
    assert not list(optimizer_home.rglob("*plan*.json"))


def test_no_provider_authority_or_silent_broadening(scripted, monkeypatch, capsys):
    for changed in (
        {"operation": "move"},
        {"destination": {"kind": "network"}},
        {"criteria": {"category": "video"}},
        {"criteria": {**FIELDS, "command": "copy"}},
        {"scope": "library"},
        {"action": "prepare"},
        {"confirm": True},
        {"criteria": {}},
        {"version": 2},
        {"criteria": {"category": "image", "largest": 5}},
        {"proposal": {"action": "prepare", "operation": "delete"}},
    ):
        result = assisted(monkeypatch, capsys, scripted, QUESTION, {**REPLY, **changed})
        assert result["status"] == "clarify"
        assert result["editable_filters"] == FIELDS
        assert "verified_filters" not in result


def test_local_binding_rechecks_context(scripted, monkeypatch, capsys):
    checked = assisted(monkeypatch, capsys, scripted, QUESTION, REPLY)[
        "verified_filters"
    ]
    for change in (
        {"question": QUESTION.replace("Copy", "Move")},
        {"question": QUESTION.replace("Dana", "Other")},
        {"question": QUESTION.replace("five", "three")},
        {"report": {"serial": "OTHER"}},
        {"criteria": {"category": "document"}},
        {"verified_filters": {**checked, "criteria": {**FIELDS, "largest": 7}}},
        {"verified_filters": {**checked, "operation": "delete"}},
        {"verified_filters": {**checked, "binding": "0" * 64}},
        {"confirm": True},
        {"provider": "codex"},
    ):
        state = {"question": QUESTION, "verified_filters": checked, **change}
        assert ask(monkeypatch, capsys, **state)["status"] == "invalid"


def test_recheck_destructive_images(scripted, monkeypatch, capsys):
    fields = {"category": "image", "largest": 2}
    for action in ("Copia", "Sposta"):
        question = action + " sul PC le due immagini più voluminose"
        result = assisted(
            monkeypatch, capsys, scripted, question, {**REPLY, "criteria": fields}
        )
        assert result["shared"] == {"question": "le due immagini più voluminose"}
        draft = ask(
            monkeypatch, capsys, question, verified_filters=result["verified_filters"]
        )["proposal"]
        assert draft["destination_kind"] == "computer"
        assert draft["criteria"].get("review_media", False) == (action == "Sposta")
        assert "approval" not in draft and "confirm" not in draft


def test_ambiguous_offline_private_or_declined_stay_local(
    scripted, monkeypatch, capsys
):
    provider, calls, _ = scripted
    offline = ask(monkeypatch, capsys, QUESTION)
    assert offline["editable_filters"] == FIELDS and "proposal" not in offline
    state = {"provider": provider, "confirm": True}
    pending = ask(monkeypatch, capsys, QUESTION.replace("Copy", "Transfer"), **state)
    assert pending["missing"] == "action"
    for extra in (
        "of Alex",
        "from Jo",
        "named Dana.jpg",
        "from /tmp",
        "FAKE123",
        "within these",
        "and confirm",
    ):
        local = ask(
            monkeypatch, capsys, f"Copy the five heaviest videos {extra} to PC", **state
        )
        assert "shared" not in local and "proposal" not in local
    denied = ask(monkeypatch, capsys, QUESTION, consent="no", **state)
    assert denied["status"] == "preview" and denied["editable_filters"] == FIELDS
    changed = ask(
        monkeypatch,
        capsys,
        QUESTION.replace("Dana", "Other"),
        consent=denied["disclosure_id"],
        **state,
    )
    assert (
        changed["status"] == "preview"
        and changed["disclosure_id"] != denied["disclosure_id"]
    )
    assert not calls


def test_unfamiliar_transfer_keeps_missing_limit_and_private_terms_local(
    scripted, monkeypatch, capsys
):
    provider, calls, _ = scripted
    state = {"provider": provider, "confirm": True}
    incomplete = ask(monkeypatch, capsys, "Copy the heaviest videos to PC", **state)
    assert incomplete["missing"] == "limit"
    preview = ask(
        monkeypatch,
        capsys,
        "5",
        previous_question=incomplete["previous_question"],
        **state,
    )
    assert preview["status"] == "preview"
    assert preview["shared"] == {"question": "5 the heaviest videos"}
    local = ask(
        monkeypatch, capsys, "Copy the five heaviest videos from Skyla to PC", **state
    )
    assert local["editable_filters"] == FIELDS and "proposal" not in local
    assert not calls
