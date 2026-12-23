"""Owner-taught queries use fresh file metadata and never grant authority."""

import io
import json
import os
import sys

import pytest

from fakes import MODIFIED, FakePhone
from mobopt import runlog, sessions
from mobopt.android.browser import file_id
from mobopt.assistant import capabilities, claude, codex, phrases
from mobopt.cli import main
from test_proposals import ask


@pytest.fixture
def local(monkeypatch, capsys):
    def invoke(*args, payload=None, serial="FAKE123"):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        code = main(["--serial", serial, "--json", *args])
        output = capsys.readouterr()
        if code:
            assert args[:2] == ("assistant", "phrases")
            assert code == 2 and not output.out
            assert (
                output.err.startswith("error: ") and len(output.err.splitlines()) == 1
            )
            return None
        return json.loads(output.out)["data"]

    return invoke


def manage(local, action, confirm=False, **fields):
    flags = ["--confirm"] if confirm else []
    return local("assistant", "phrases", *flags, payload={"action": action, **fields})


def teach(local, pattern, meaning, **extra):
    fields = dict(pattern=pattern, meaning=meaning, **extra)
    preview = manage(local, "review", **fields)
    assert preview["status"] == "review"
    return manage(local, "save", True, **fields, review=preview["review"])["rules"][0]


def test_only_confirmed_meaning_survives(local, monkeypatch, capsys):
    pattern = "Show videos sorted by size, first five"
    params = {"category": "video", "largest": 5}

    def response(*_):
        return {
            "answer": json.dumps({"version": 1, "kind": "criteria", "criteria": params})
        }

    monkeypatch.setattr(codex, "explain", response)
    online = ask(monkeypatch, capsys, pattern, provider="codex", confirm=True)
    assert online["proposal"]["criteria"]["largest"] == 5 and "shared" in online
    assert manage(local, "list")["rules"] == []
    fields = dict(pattern=pattern, meaning=pattern)
    review = manage(local, "review", **fields)
    assert review["interpretation"] == online["proposal"]
    denied = [
        manage(local, "save", **fields, review=review["review"]),
        manage(local, "save", True, **fields),
        manage(local, "save", True, **fields, review=review["review"], temporary=True),
        manage(local, "save", True, **fields, review=review["review"], approval=True),
        manage(
            local,
            "save",
            True,
            pattern="heavy rotation",
            meaning="delete videos",
            review=review["review"],
        ),
    ]
    assert all(result is None for result in denied)
    assert not phrases.registry("FAKE123").exists()
    rule = teach(local, **fields)
    assert rule["proposal"] == online["proposal"]

    def forbidden(*_):
        pytest.fail("saved queries never consult a provider")

    for provider in (codex, claude):
        monkeypatch.setattr(provider, "explain", forbidden)
    for provider in (None, "codex", "claude"):
        result = ask(monkeypatch, capsys, pattern, provider=provider, confirm=True)
        assert result["learned"] and result["proposal"] == rule["proposal"]
        assert "shared" not in result and "usage" not in result


def test_reviewed_category_is_exact_masked_and_never_approves_a_draft(
    local, monkeypatch, capsys
):
    phrase = "Show the five largest dreamreel files"
    fields = {"category": "video", "largest": 5}
    for bad in (
        {"criteria": {**fields, "largest": 6}},
        {"criteria": {"category": "video"}},
        {"criteria": {**fields, "name": "Private"}},
        {"criteria": fields, "review": "token"},
        {"criteria": fields, "operation": "delete"},
    ):
        assert manage(local, "review", pattern=phrase, meaning=bad) is None
    rule = teach(local, phrase, {"criteria": fields})
    assert rule["pattern"] == "show the five largest … files"
    assert "dreamreel" not in phrases.registry("FAKE123").read_text()
    for other in (
        phrase.replace("dreamreel", "freshreel"),
        phrase.replace("five", "two"),
        phrase.replace("Show", "Delete"),
        phrase + " except 2024",
    ):
        assert "learned" not in ask(monkeypatch, capsys, other)
    result = ask(monkeypatch, capsys, phrase, provider="codex", confirm=True)
    assert result["learned"] and result["proposal"] == rule["proposal"]
    assert not {"shared", "usage", "plan", "consent"} & result.keys()
    corrected = teach(
        local, rule["pattern"], "show the five largest photos", id=rule["id"]
    )
    assert ask(monkeypatch, capsys, phrase)["proposal"] == corrected["proposal"]


def plan(local, phone, draft):
    entries = [
        dict(
            id=file_id(phone.serial, path),
            path=path,
            size=len(content),
            modified=MODIFIED,
        )
        for path, content in phone.files.items()
    ]
    files = local(
        "files",
        "filter",
        serial=phone.serial,
        payload={
            "serial": phone.serial,
            "criteria": draft["criteria"],
            "files": entries,
        },
    )
    selection = local(
        "files",
        "select",
        serial=phone.serial,
        payload={
            "serial": phone.serial,
            "action": "select-matching",
            "scan_status": "complete",
            "files": [file for file in entries if file["id"] in files["matching"]],
        },
    )
    return local(
        "transfer",
        "plan",
        "--mode",
        draft["operation"],
        "--alias",
        draft["destination_alias"],
        serial=phone.serial,
        payload=selection,
    )


def test_repeated_operation_rechecks_current_files_and_alias(
    local, tmp_path, monkeypatch, capsys
):
    archive = tmp_path / "Archive"
    archive.mkdir()
    phone = FakePhone({"/sdcard/DCIM/Camera/IMG_20240102.jpg": b"picture"})
    monkeypatch.setattr("mobopt.transfer.select_device", lambda serial: phone)
    alias = local(
        "transfer",
        "aliases",
        "--register",
        "Private Storage",
        "--dest",
        str(archive),
        "--confirm",
    )["aliases"][0]
    phrase = "portami gli scatti in archivio"
    rule = teach(local, phrase, 'copia gli scatti su "Private Storage"')
    assert rule["pattern"] == "… gli scatti in archivio"
    data = phrases.registry(phone.serial).read_text()
    assert alias["id"] in data
    for private in (
        str(archive),
        phone.serial,
        "IMG_",
        "Private Storage",
        "portami",
        "review",
        "plan",
        "confirm",
    ):
        assert private not in data

    def preview(expected):
        result = ask(monkeypatch, capsys, phrase)
        assert result["learned"]
        draft = result["proposal"]
        assert draft["destination_alias"] == expected
        assert set(draft) == {"action", "criteria", "operation", "destination_alias"}
        return plan(local, phone, draft)

    first = preview("Private Storage")
    phone.files = {
        "/sdcard/DCIM/Camera/IMG_20240103.jpg": b"new",
        "/sdcard/Movies/Film.mp4": b"movie",
    }
    local(
        "transfer", "aliases", "--rename", alias["id"], "--name", "Backups", "--confirm"
    )
    second = preview("Backups")
    assert first["plan"] != second["plan"]
    assert [item["id"] for item in second["items"]] == [
        file_id(phone.serial, "/sdcard/DCIM/Camera/IMG_20240103.jpg")
    ]
    assert (
        not list(archive.iterdir())
        and len(phone.files) == 2
        and not runlog.read_journal()
    )
    assert phrases.registry(phone.serial).read_text() == data
    local("transfer", "aliases", "--forget", alias["id"], "--confirm")
    local(
        "transfer",
        "aliases",
        "--register",
        "Backups",
        "--dest",
        str(archive),
        "--confirm",
    )
    assert ask(monkeypatch, capsys, phrase)["status"] == "clarify"
    assert manage(local, "forget", True, id=rule["id"])["rules"] == []


def test_generic_destination_rechecks_ambiguity_and_volume(
    local, tmp_path, monkeypatch, capsys
):
    def register(name):
        folder = tmp_path / name
        folder.mkdir()
        entries = local(
            "transfer",
            "aliases",
            "--register",
            name,
            "--kind",
            "network",
            "--dest",
            str(folder),
            "--confirm",
        )["aliases"]
        return next(row["id"] for row in entries if row["name"] == name)

    register("Private")
    phrase = "routine backup"
    # A name may be used in a meaning but may not leak through a trigger.
    for pattern in ("copy videos to Private", "bring videos to Private"):
        assert (
            manage(local, "review", pattern=pattern, meaning="copy videos to Private")
            is None
        )
    rule = teach(local, phrase, "Copy the two heaviest images to the network drive")
    assert rule["proposal"]["destination_alias"] == "Private"
    assert "private" not in phrases.registry("FAKE123").read_text().lower()
    second = register("Other")
    result = ask(monkeypatch, capsys, phrase, provider="claude", confirm=True)
    assert result["status"] == "clarify" and "destination" in result["answer"]
    assert "proposal" not in result and "shared" not in result
    invalid = manage(local, "list")["rules"][0]
    assert invalid["reason"] and invalid["proposal"] is None
    local("transfer", "aliases", "--forget", second, "--confirm")
    assert ask(monkeypatch, capsys, phrase)["proposal"] == rule["proposal"]
    (tmp_path / "Private").rename(tmp_path / "Offline")
    (tmp_path / "Private").mkdir()
    assert ask(monkeypatch, capsys, phrase)["status"] == "clarify"


def test_skip_unsafe_neighbors_and_reuse_legacy_binding(
    local, tmp_path, monkeypatch, capsys
):
    alias = local(
        "transfer", "aliases", "--register", "NAS", "--dest", str(tmp_path), "--confirm"
    )["aliases"][0]
    phrase = "copy videos to nas"
    entry = {
        "version": 1,
        "match": phrases.match_key("FAKE123", phrase),
        "pattern": phrase,
        "enabled": True,
        "intent": {
            "action": "copy",
            "params": {"category": "video"},
            "destination": alias["id"],
        },
    }
    key = "a" * 32
    path = phrases.registry("FAKE123")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                key: entry,
                "b" * 32: None,
                "c" * 32: {
                    **entry,
                    "version": 99,
                    "match": "f" * 64,
                    "pattern": "private",
                },
            }
        )
    )
    rules = manage(local, "list")["rules"]
    assert all(r["reason"] and not r["enabled"] for r in rules[1:])
    assert "private" not in json.dumps(rules)
    assert ask(monkeypatch, capsys, phrase)["learned"]
    assert manage(local, "review", pattern="quick check", meaning="show videos")
    assert manage(local, "forget", True, id="b" * 32)
    assert phrases.read("FAKE123")[key] == entry


@pytest.mark.parametrize(
    ("pattern", "meaning"),
    [
        ("show photos", "delete photos"),
        ("non raduna i filmati", "select videos"),
        ("excluding videos", "show videos"),
        ("marked videos", "copy videos"),
        ("transfer photos", "delete photos"),
        ("show only my dreamreel files", "show videos"),
        ("show files of Alice", "show photos"),
        ("remove videos", "select videos"),
        ("ignore videos", "show videos"),
        ("raduna i filmati", "show photos"),
        ("riordina gli scatti", "delete these"),
        ("heavy rotation", "show videos named alice"),
        ("heavy rotation", "show extension alice"),
        ("weekly roundup over 3 GB", "show videos over 3 MB"),
        ("raduna i filmati oltre 2 GB", "show videos"),
        ("pesanti", "show only photos"),
        ("FAKE123 files", "show photos"),
        ("Alice Smith", "show photos"),
        ("photos of Alice", "show photos"),
        ("IMG_1234.jpg", "show photos"),
        ("heavy rotation", "show /sdcard/notes.pdf"),
        ("copy these", "copy photos"),
        ("heavy rotation", "delete selected"),
        ("heavy rotation", "move all photos and delete screenshots"),
    ],
)
def test_refuse_private_or_unverifiable_templates(local, pattern, meaning):
    assert manage(local, "review", pattern=pattern, meaning=meaning) is None
    assert not phrases.registry("FAKE123").exists()


def test_explicit_correction_disable_forget_and_isolation(local, monkeypatch, capsys):
    phrase = "raduna i filmati oltre 1 GB"
    meaning = "select videos over 1 GB"
    rule = teach(local, phrase, meaning)
    assert rule["proposal"]["criteria"]["min_bytes"] == 2**30 + 1
    assert manage(local, "review", pattern=phrase, meaning=meaning) is None
    for other in (
        "non " + phrase,
        phrase + " salvo luglio",
        phrase.replace("GB", "MB"),
        phrase.replace("1", "2"),
    ):
        assert "learned" not in ask(monkeypatch, capsys, other)
    assert "learned" not in ask(monkeypatch, capsys, phrase, report={"serial": "OTHER"})
    assert "learned" not in ask(monkeypatch, capsys, phrase, connected=False)
    assert ask(monkeypatch, capsys, phrase.upper())["learned"]
    assert not manage(local, "disable", True, id=rule["id"])["rules"][0]["enabled"]
    assert "learned" not in ask(monkeypatch, capsys, phrase)
    manage(local, "enable", True, id=rule["id"])
    teach(
        local, "riordina gli scatti", "show the latest 3 camera photos", id=rule["id"]
    )
    assert "learned" not in ask(monkeypatch, capsys, phrase)
    assert (
        ask(monkeypatch, capsys, "riordina gli scatti")["proposal"]["criteria"][
            "latest"
        ]
        == 3
    )
    assert manage(local, "forget", True, id=rule["id"])["rules"] == []
    assert not phrases.read("FAKE123")


def test_stale_capability_conflict_and_invalid_storage(local, monkeypatch, capsys):
    pattern = "heavy rotation"
    rule = teach(local, pattern, "show the 5 largest videos")
    path = phrases.registry("FAKE123")
    entries = phrases.read("FAKE123")
    item = entries[rule["id"]]
    tools = capabilities.catalog(connected=True, profile=True)
    with monkeypatch.context() as patch:
        tools["show"]["available"] = False
        patch.setattr(capabilities, "catalog", lambda **kwargs: tools)
        assert ask(monkeypatch, capsys, pattern)["status"] == "clarify"
    with monkeypatch.context() as patch:
        patch.setattr(sessions, "current", lambda: "a" * 32)
        assert phrases.lookup("FAKE123", pattern, None) is None
    for invalid in (
        {**entries, "f" * 32: item},
        {rule["id"]: {**item, "version": 77}},
        {rule["id"]: {**item, "confirm": True}},
        {
            rule["id"]: {
                **item,
                "intent": {
                    "action": "delete",
                    "params": {"largest": True},
                    "destination": None,
                },
            }
        },
        {
            rule["id"]: {
                **item,
                "intent": {
                    "action": "delete",
                    "params": {"category": None},
                    "destination": None,
                },
            }
        },
    ):
        path.write_text(json.dumps(invalid))
        assert ask(monkeypatch, capsys, pattern)["status"] == "clarify"
        assert all(
            rule["reason"] and rule["proposal"] is None
            for rule in manage(local, "list")["rules"]
        )


def test_duplicate_meaning_fails_before_review(monkeypatch, capsys):
    raw = '{"action":"review","pattern":"heavy rotation","meaning":"show photos","meaning":"delete photos"}'
    monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
    assert main(["--serial", "FAKE123", "--json", "assistant", "phrases"]) == 2
    assert not capsys.readouterr().out
    assert not phrases.registry("FAKE123").exists()


@pytest.fixture
def customer(local, monkeypatch):
    if os.name != "posix":
        pytest.skip("operator sessions require POSIX")

    def start():
        session = local("operator", "begin", "--confirm")["session"]
        monkeypatch.setenv(sessions.VARIABLE, session)

    return start


@pytest.mark.parametrize("close", ["end", "startup"])
def test_professional_template_recomputes_each_customer_review(
    customer, local, tmp_path, monkeypatch, capsys, close
):
    def forbidden(*_):
        pytest.fail("professional shortcut must stay offline")

    for provider in (codex, claude):
        monkeypatch.setattr(provider, "explain", forbidden)
    monkeypatch.setattr("socket.create_connection", forbidden)
    scope = {"scope": "professional"}
    phrase = "pezzi grossi"
    archive = tmp_path / "Shop"
    archive.mkdir()
    customer()
    assert phrase in manage(local, "list", **scope)["patterns"]
    assert manage(local, "list", **scope)["rules"] == []
    alias = local(
        "transfer", "aliases", "--register", "NAS", "--dest", str(archive), "--confirm"
    )["aliases"][0]
    meaning = "Copia i 2 video più grandi sul NAS"
    rule = teach(local, phrase, meaning, **scope)
    path = phrases.registry("FAKE123")
    stored = path.read_text()
    assert json.loads(stored) == {
        rule["id"]: {
            "version": 1,
            "pattern": phrase,
            "match": phrases.match_key("FAKE123", phrase),
            "enabled": True,
            "intent": {
                "action": "copy",
                "params": {"category": "video", "largest": 2},
                "destination": alias["id"],
                "generic": "nas",
            },
        }
    }

    def preview(serial, clips):
        phone = FakePhone(clips, {"getprop ro.product.model": "Example"})
        phone.serial = serial
        monkeypatch.setattr("mobopt.transfer.select_device", lambda _: phone)
        result = ask(
            monkeypatch,
            capsys,
            phrase,
            report={"serial": serial},
            provider="codex",
            confirm=True,
            criteria={"name": "unrelated"},
            selection_count=3,
        )
        assert result["learned"] and result["proposal"] == rule["proposal"]
        assert not {"shared", "usage", "plan", "consent"} & result.keys()
        draft = plan(local, phone, result["proposal"])
        assert draft["alias"] == "NAS"
        assert not list(archive.iterdir()) and phone.files == clips
        assert path.read_text() == stored
        return draft

    first = preview("FAKE123", {"/sdcard/Movies/First.mp4": b"one"})
    old = sessions.current()
    workspace = runlog.home()
    (workspace / "private").write_text("private customer question")
    pending = dict(
        scope="professional", pattern="quick check", meaning="show documents"
    )
    review = manage(local, "review", **pending)["review"]
    if close == "startup":
        # A new desktop process no longer has the old runtime identity.
        monkeypatch.delenv(sessions.VARIABLE)
    local("operator", close, "--confirm")
    assert not workspace.exists()
    customer()
    second = preview(
        "FAKE456",
        {
            "/sdcard/Movies/Small.mp4": b"x",
            "/sdcard/Movies/Middle.mp4": b"xx",
            "/sdcard/Movies/Large.mp4": b"xxx",
            "/sdcard/Download/Skip.pdf": b"document",
        },
    )
    assert first["plan"] != second["plan"]
    assert first["destination"] != second["destination"]
    assert (
        local(
            "assistant",
            "phrases",
            "--confirm",
            serial="FAKE456",
            payload=dict(**pending, review=review, action="save"),
        )
        is None
    )
    assert local(
        "assistant", "phrases", serial="FAKE456", payload=dict(**scope, action="list")
    )["rules"] == [rule]
    assert {item["id"] for item in second["items"]} == {
        file_id("FAKE456", "/sdcard/Movies/Middle.mp4"),
        file_id("FAKE456", "/sdcard/Movies/Large.mp4"),
    }
    for value in (old, "FAKE123", "First.mp4", first["plan"], first["destination"]):
        assert value not in stored and value not in json.dumps(second)
    local("transfer", "aliases", "--forget", alias["id"], "--confirm", serial="FAKE456")
    assert (
        ask(monkeypatch, capsys, phrase, report={"serial": "FAKE456"})["status"]
        == "clarify"
    )


def test_explicit_professional_management_is_isolated(
    customer, local, monkeypatch, capsys
):
    phrase = "heavy rotation"
    scope = {"scope": "professional"}
    personal = teach(local, phrase, "show photos")
    path = phrases.registry("FAKE123")
    original = path.read_bytes()
    assert manage(local, "list", **scope) is None
    customer()
    assert manage(local, "list") is None
    assert manage(local, "list", **scope)["rules"] == []
    assert "learned" not in ask(monkeypatch, capsys, phrase)
    request = dict(pattern=phrase, meaning="select videos")
    assert manage(local, "review", **request) is None
    review = manage(local, "review", **scope, **request)["review"]
    assert manage(local, "save", **scope, **request, review=review) is None
    local("operator", "end", "--confirm")
    customer()
    assert manage(local, "save", True, **scope, **request, review=review) is None
    rule = teach(local, **request, **scope)
    key = rule["id"]
    assert manage(local, "forget", True, id=personal["id"], **scope) is None
    updated = teach(local, phrase, "show documents", id=key, **scope)
    assert ask(monkeypatch, capsys, phrase)["proposal"] == updated["proposal"]
    assert path.read_bytes() == original
    assert not manage(local, "disable", True, id=key, **scope)["rules"][0]["enabled"]
    assert "learned" not in ask(monkeypatch, capsys, phrase)
    assert path.read_bytes() == original
    assert manage(local, "forget", True, id=key, **scope)["rules"] == []
    local("operator", "end", "--confirm")
    local("operator", "personal", "--confirm")
    monkeypatch.delenv(sessions.VARIABLE)
    assert path.read_bytes() == original
    assert ask(monkeypatch, capsys, phrase)["proposal"] == personal["proposal"]


def test_professional_catalog_rejects_private_or_ambiguous_templates(customer, local):
    customer()
    fields = dict(scope="professional", pattern="quick check", meaning="show videos")
    for extra in (
        {"pattern": "Alice videos"},
        {"pattern": "FAKE123"},
        {"pattern": "quick check over 2 GB"},
        {"meaning": "show videos named Alice"},
        {"meaning": {"criteria": {"category": "video"}}},
        {"meaning": "delete selected"},
        {"meaning": "copy /sdcard/Movies/First.mp4"},
        {"meaning": "show the largest videos"},
        {"meaning": "show the 4567 largest videos"},
        {"meaning": "show videos from 2026"},
        {"meaning": "photos or videos"},
        {"meaning": "copia le foto sul NAS"},
        {"answer": "previous answer"},
        {"confirm": True},
        {"selection": ["previous"]},
    ):
        payload = {"action": "review", **fields, **extra}
        result = local("assistant", "phrases", payload=payload)
        assert result is None, extra
    assert not phrases.registry("FAKE123").exists()


def test_phrase_disk_error_is_local(monkeypatch, capsys):
    def failed(*args):
        raise OSError("private path")

    monkeypatch.setattr(phrases, "read", failed)
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"action":"list"}'))
    assert main(["--serial", "FAKE123", "--json", "assistant", "phrases"]) == 2
    output = capsys.readouterr()
    assert (
        not output.out
        and output.err
        == "error: check local phrase storage permissions and free space\n"
    )
