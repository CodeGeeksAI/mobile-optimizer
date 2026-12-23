"""Measure the effect of an interpretation against a separately specified goal."""

import io
import json
import os
import subprocess
import sys

import pytest

from fakes import FIXTURES, fixture
from mobopt.android import browser
from mobopt.android.file_filters import Criteria
from mobopt.assistant import claude, codex
from mobopt.cli import main

PHONE = json.loads(fixture("structured-requests/phone.json"))
REVIEW = json.loads(fixture("structured-requests/review.json"))
HOLDOUT = json.loads(fixture("structured-requests/holdout.json"))
DESTINATIONS = {
    "network drive": "network",
    "disco di rete": "network",
    "nas": "network",
    "pc": "computer",
    "mio pc": "computer",
    "my pc": "computer",
    "computer": "computer",
}


@pytest.fixture(scope="module")
def inventory(tmp_path_factory):
    # Exercise the same fake adb, metadata join and stream consumed by React.
    assert os.access(FIXTURES / "bridge/adb", os.X_OK)

    home = str(tmp_path_factory.mktemp("replay"))
    stream = subprocess.check_output(
        [
            sys.executable,
            str(FIXTURES.parents[1] / "scripts/mobile_optimizer.py"),
            "--json",
            "--serial",
            PHONE["serial"],
            "files",
            "scan",
            "--stream",
        ],
        env={
            "HOME": home,
            "MOBILE_OPTIMIZER_HOME": home,
            "PATH": str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"],
            "FAKE_ADB_STATE": "pair",
            "FAKE_SCAN": "structured",
        },
        text=True,
        timeout=15,
    )
    *batches, final = map(json.loads, stream.splitlines())
    assert final["event"] == "final"
    assert final["data"]["status"] == "partial"
    assert final["data"]["gap_reasons"] == {PHONE["gap"]: "permission"}
    files = [file for batch in batches for file in batch["data"]["files"]]
    assert len(files) == len(PHONE["files"])
    return files


@pytest.fixture
def cli(capsys, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("unexpected provider traffic")

    for provider in (codex, claude):
        monkeypatch.setattr(provider, "explain", forbidden)
        monkeypatch.setattr(provider, "request", forbidden)

    def invoke(*args, request):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        code = main(["--json", "--serial", PHONE["serial"], *args])
        output = capsys.readouterr()
        assert code == 0, output.err
        return json.loads(output.out)["data"]

    return invoke


def cases():
    for source, goals in (("review", REVIEW), ("holdout", HOLDOUT)):
        for key, group in goals.items():
            for language in ("it", "en"):
                for index, question in enumerate(group[language], 1):
                    label = f"{source}-{key}-{language}-{index}"
                    yield pytest.param(question, REVIEW[key]["expected"], id=label)


def test_request_corpus():
    def phrases(groups):
        return [
            text
            for group in groups.values()
            for lang in ("it", "en")
            for text in group[lang]
        ]

    assert REVIEW.keys() == HOLDOUT.keys()
    assert len(set(phrases(REVIEW))) == len(phrases(REVIEW)) == 24
    assert len(set(phrases(HOLDOUT))) == len(phrases(HOLDOUT)) == 8
    assert set(phrases(REVIEW)).isdisjoint(phrases(HOLDOUT))
    assert len(set(PHONE["hidden_marks"])) == 3
    assert set(PHONE["hidden_marks"]) <= {f["path"] for f in PHONE["files"]}
    assert set(PHONE["hidden_marks"]).isdisjoint(REVIEW["pdf"]["expected"]["files"])
    assert (
        len({d["name"] for d in PHONE["destinations"] if d["kind"] == "network"}) == 2
    )


def check_effect(cli, inventory, proposal, expected):
    assert proposal["action"] == expected["action"]
    assert proposal.get("operation") == expected.get("operation")
    assert proposal.get("scope", "library") == expected["scope"]
    assert not proposal.get("within_results")
    alias = proposal.get("destination_alias")
    destination = DESTINATIONS[alias.casefold()] if alias else None
    assert destination == expected["destination"]
    assert proposal.get("destination_kind") == destination
    filters = proposal["criteria"]
    # A redundant category is equivalent only for this known final suffix.
    normalized = dict(filters)
    if (
        normalized.get("extensions") == ["pdf"]
        and normalized.get("category") == "document"
    ):
        normalized.pop("category")
    assert Criteria(**normalized) == Criteria(**expected["criteria"])
    data = cli(
        "files",
        "filter",
        request=dict(serial=PHONE["serial"], files=inventory, criteria=filters),
    )
    paths = {f["id"]: f["path"] for f in inventory}
    assert [paths[key] for key in data["matching"]] == expected["files"]
    assert [paths[key] for key in data["uncertain"]] == expected["uncertain"]
    assert (data["count"], data["bytes"]) == (len(expected["files"]), expected["bytes"])


@pytest.fixture(params=["offline", "codex", "claude"])
def local(cli, request):
    provider = request.param
    args = [] if provider == "offline" else ["--provider", provider, "--billing", "api"]
    report = {"serial": PHONE["serial"], "total_bytes": 1000, "free_bytes": 200}

    def propose(question):
        data = cli(
            "assistant",
            "propose",
            *args,
            request={"question": question, "report": report},
        )
        assert "shared" not in data
        return data

    return propose


@pytest.mark.parametrize(
    "question,reason",
    [
        ("Copia le immagini di novembre sul PC", "incomplete"),
        ("Copy the images from November to the PC", "incomplete"),
        ("Mostrami i video che mostrano il mare", "unsupported"),
        ("Show videos showing the sea", "unsupported"),
    ],
)
def test_local_boundaries(local, question, reason):
    data = local(question)
    assert data["reason"] == reason
    assert "proposal" not in data and "evidence" not in data
    if reason == "incomplete":
        assert data["status"] == "clarify" and data["missing"] == "year"
    else:
        assert data["status"] == "content"


@pytest.mark.parametrize("question,expected", list(cases()))
def test_request_replay(cli, local, inventory, question, expected):
    data = local(question)
    assert data["status"] == "proposed"
    check_effect(cli, inventory, data["proposal"], expected)


@pytest.mark.parametrize("question,expected", list(cases()))
def test_host_replay(cli, inventory, question, expected, monkeypatch, optimizer_home):
    monkeypatch.setenv(
        "PATH", str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"]
    )
    monkeypatch.setenv("FAKE_ADB_STATE", "pair")
    monkeypatch.setenv("FAKE_SCAN", "structured")
    # Only the engine can set review_media. A host supplies the user's filters.
    fields = dict(expected["criteria"])
    fields.pop("review_media", None)
    if "documenti" in question.split():
        fields["category"] = "document"
    candidate = {
        "version": 1,
        "kind": "request",
        "scope": expected["scope"],
        "action": expected["action"],
        "criteria": fields,
    }
    if expected["action"] == "prepare":
        candidate["operation"] = expected["operation"]
        candidate["destination"] = {"kind": expected["destination"]}
    data = cli(
        "assistant", "propose", request={"question": question, "candidate": candidate}
    )
    assert data["reason"] == "ready"
    assert data["host_usage"] is None and data["budget"]["calls"] == 0
    check_effect(cli, inventory, data["proposal"], expected)
    evidence = data["evidence"]
    assert evidence["coverage"] == "partial" and evidence["gap_count"] == 1
    assert evidence["bytes"] == expected["bytes"]
    assert [row["id"] for row in evidence["files"]] == [
        browser.file_id(PHONE["serial"], path) for path in expected["files"]
    ]
    if expected["destination"]:
        assert evidence["destination"] == {"status": "unresolved"}
    assert not list(optimizer_home.rglob("*.jsonl"))
