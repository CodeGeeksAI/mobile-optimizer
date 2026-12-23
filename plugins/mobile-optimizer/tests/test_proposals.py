"""Questions submitted to the CLI. No real device, file or provider."""

import io
import json
import sys

import pytest
from mobopt.assistant import claude, codex
from mobopt.cli import main


def ask(monkeypatch, capsys, question, *, provider=None, confirm=False, **state):
    payload = {
        "question": question,
        "api_key": "invented",
        "report": {"serial": "FAKE123", "total_bytes": 1000, "free_bytes": 50},
        **state,
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    args = ["--json", "assistant", "propose"]
    if provider:
        args.extend(["--provider", provider, "--billing", "api"])
    if confirm:
        args.append("--confirm")
    assert main(args) == 0
    out = capsys.readouterr()
    assert "invented" not in out.out + out.err
    return json.loads(out.out)["data"]


@pytest.mark.parametrize(
    ("question", "expected", "exact"),
    [
        ("Show videos with Mare in the name", "show", False),
        ('Sposta tutti i video che hanno "mare" nel nome', "prepare", False),
        ("Sposta tutti i video con “Mare” nel nome", "prepare", False),
        ("Select videos named exactly Mare", "select", True),
        ("Sposta i video con nome esatto “Mare”", "prepare", True),
        ("Trova video chiamati esattamente Mare", "show", True),
    ],
)
def test_literal_stays_local(monkeypatch, capsys, question, expected, exact):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(monkeypatch, capsys, question, provider="codex", confirm=True)
    assert "shared" not in result
    proposal = result["proposal"]
    assert proposal["action"] == expected
    assert proposal["criteria"]["name"].casefold() == "mare"
    assert proposal["criteria"]["exact_name"] is exact
    assert proposal["criteria"]["category"] == "video"
    if expected == "prepare":
        assert proposal["operation"] == "move"


@pytest.mark.parametrize(
    "question, frozen",
    [
        ("Solo WhatsApp", False),
        ("Only WhatsApp", False),
        ("Fra questi, solo WhatsApp", True),
        ("Solo WhatsApp tra questi", True),
        ("Only WhatsApp among these", True),
        ("Within these, show only WhatsApp", True),
    ],
)
def test_ranked_refinements_stay_local(monkeypatch, capsys, question, frozen):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    prior = ask(monkeypatch, capsys, "Show the 10 largest videos")["proposal"]
    result = ask(
        monkeypatch,
        capsys,
        question,
        provider="codex",
        confirm=True,
        criteria=prior["criteria"],
        selection_count=3,
    )
    assert "shared" not in result
    change = result["proposal"]
    assert change["action"] == "narrow"
    assert change["criteria"] == {**prior["criteria"], "source": "whatsapp"}
    assert change.get("within_results", False) is frozen


@pytest.mark.parametrize("question", ["Fra questi solo WhatsApp", "Add these"])
def test_no_frozen_reference_without_a_view(monkeypatch, capsys, question):
    assert ask(monkeypatch, capsys, question)["status"] == "clarify"


def test_whatsapp_follow_up_and_undo(monkeypatch, capsys):
    def proposal(question, **state):
        return ask(monkeypatch, capsys, question, **state)["proposal"]

    show = proposal("Show everything from WhatsApp in 2026")
    assert show == proposal("Mostra tutto da WhatsApp nel 2026")
    assert show["action"] == "show"
    criteria = show["criteria"]
    assert criteria["source"] == "whatsapp"
    assert criteria["date_basis"] == "app-file"
    assert criteria["date_from"] == "2026-01-01"
    assert criteria["date_to"] == "2026-12-31"
    photos = proposal("Seleziona solo le foto", criteria=criteria)
    assert photos == proposal("Select only the photos", criteria=criteria)
    assert photos["criteria"] == {**criteria, "category": "photo"}
    assert proposal("Move these to the NAS", selection_count=2) == {
        "action": "prepare",
        "destination_alias": "NAS",
        "destination_kind": "network",
        "operation": "move",
    }
    assert proposal("Annulla") == proposal("undo") == {"action": "undo"}
    assert proposal("Mostra lo spazio") == {"action": "navigate", "view": "storage"}
    assert proposal("Quanto spazio ho?") == {"action": "explain"}


@pytest.mark.parametrize(
    ("question", "extensions"),
    [
        ("ci sono dei pdf?", ["pdf"]),
        ("Are there any PDFs?", ["pdf"]),
        ("Do I have any .GPX files?", ["gpx"]),
        ("Mostrami PDF, ZIP e GPX", ["pdf", "zip", "gpx"]),
        (
            "Find Office or zip files",
            ["doc", "docx", "xls", "xlsx", "ppt", "pptx", "zip"],
        ),
        ("Trova file con estensione tcx", ["tcx"]),
        ("Find files with extension .tcx", ["tcx"]),
        ("Show .tcx and .TCX files", ["tcx"]),
    ],
)
def test_formats_replace_photo_view_locally(monkeypatch, capsys, question, extensions):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(
        monkeypatch,
        capsys,
        question,
        provider="codex",
        confirm=True,
        criteria={"latest": 5, "category": "photo"},
    )
    assert "shared" not in result
    assert result["proposal"]["action"] == "show"
    criteria = result["proposal"]["criteria"]
    assert criteria["extensions"] == extensions
    assert "latest" not in criteria and criteria["category"] is None


def test_qualified_format_search(monkeypatch, capsys):
    question = "Find PDF and GPX files from Telegram in 2023 over 10 bytes named Trip"
    criteria = ask(monkeypatch, capsys, question)["proposal"]["criteria"]
    assert criteria["extensions"] == ["pdf", "gpx"]
    assert criteria["source"] == "telegram"
    assert criteria["name"] == "Trip" and criteria["exact_name"]
    assert criteria["min_bytes"] == 11 and criteria["date_from"] == "2023-01-01"
    for question in ("prendimi i PDF", "PDF files except ZIP", "PDF or photos"):
        assert ask(monkeypatch, capsys, question)["status"] == "clarify"


def test_preparation_only(monkeypatch, capsys):
    question = "seleziona tutti gli screenshot e cancellali dal telefono?"
    proposal = ask(monkeypatch, capsys, question)["proposal"]
    assert (
        proposal
        == ask(monkeypatch, capsys, "Select all screenshots and delete them")[
            "proposal"
        ]
    )
    assert set(proposal) == {"action", "operation", "criteria"}
    assert proposal["action"] == "prepare" and proposal["operation"] == "delete"
    assert proposal["criteria"]["category"] == "screenshot"
    for phrase in (
        "Mostrami gli screenshot e cancellali",
        "Show screenshots and delete them",
    ):
        assert ask(monkeypatch, capsys, phrase)["proposal"] == proposal
    assert "proposal" not in ask(
        monkeypatch, capsys, "Do I have screenshots and delete them?"
    )
    assert ask(monkeypatch, capsys, "Move those")["status"] == "clarify"


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Show videos showing the sea", "content"),
        ("Show photos of my dog", "content"),
        ("Seleziona i video in cui si vede il mare", "content"),
        ("Videos received on WhatsApp", "message"),
        ("Show me the usual", "clarify"),
        ("Delete or move the photos", "clarify"),
        ("Select photos with name", "clarify"),
        ("Exclude July", "clarify"),
    ],
)
def test_unsupported_keeps_view_private(monkeypatch, capsys, question, expected):
    monkeypatch.setattr(claude, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(monkeypatch, capsys, question, provider="claude", confirm=True)
    assert result["status"] == expected
    assert "proposal" not in result and "shared" not in result


@pytest.mark.parametrize(
    "reply",
    [
        "not JSON",
        '{"action":"delete","criteria":{"category":"video"}}',
        '{"action":"select","criteria":{"category":"video"}}',
        '{"action":"show","confirm":true,"criteria":{"category":"video"}}',
        '{"action":"show","criteria":{"command":"adb"}}',
        '{"action":"show","criteria":{"category":"video","min_bytes":false}}',
        '{"action":"show","criteria":{"name":"sea"}}',
        '{"action":"show","criteria":{"exclude_month":13}}',
        '{"action":"show","criteria":{"date_from":"2026-02-31"}}',
        '{"action":"show","criteria":{"category":"video","category":"image"}}',
        '{"action":"show","criteria":{}}',
    ],
)
def test_untrusted_or_malformed_proposals(monkeypatch, capsys, reply):
    monkeypatch.setattr(codex, "explain", lambda *_: {"answer": reply, "usage": {}})
    question = "Show videos over 1 GB sorted by size, first five"
    result = ask(monkeypatch, capsys, question, provider="codex", confirm=True)
    assert result["shared"] == {"question": question}
    assert result["status"] == "clarify"
    assert "proposal" not in result and "answer" not in result


def test_confirmed_metadata_proposal_minimizes_context(monkeypatch, capsys):
    shared = []

    def translate(prompt, *args):
        shared.append(json.loads(prompt.splitlines()[-1]))
        return {
            "answer": '{"version":1,"kind":"criteria","criteria":{"category":"video","min_bytes":1073741825,"largest":5}}',
            "model": "sample",
            "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
        }

    monkeypatch.setattr(claude, "explain", translate)
    question = "Select only the videos larger than 1 GB sorted by size, first five"
    state = {
        "provider": "claude",
        "criteria": {"name": "LocalSecret"},
        "selection_count": 5,
    }
    assert ask(monkeypatch, capsys, question, **state)["status"] == "preview"
    assert not shared
    result = ask(monkeypatch, capsys, question, **state, confirm=True)
    assert shared == [result["shared"]] == [{"question": question}]
    assert result["model"] == "sample" and result["usage"]["total_tokens"] == 15
    assert result["proposal"]["criteria"]["min_bytes"] == (1 << 30) + 1
    assert result["proposal"]["criteria"]["name"] == "LocalSecret"


def test_goal_intersects_existing_filters_and_declines_unknown_constraints(
    monkeypatch, capsys
):
    question = "Recover 20 GB without touching photos or videos from 2024 onward"
    existing = {"date_to": "2021-08-31", "source": "camera", "min_bytes": 3 * 1024**3}
    result = ask(monkeypatch, capsys, question, criteria=existing)
    assert result["proposal"]["target_bytes"] == 20 * 1024**3
    criteria = result["proposal"]["criteria"]
    assert criteria["category"] == "video"
    assert all(criteria[k] == v for k, v in existing.items())
    assert (
        ask(monkeypatch, capsys, "Free 20 GB except my favorites")["status"]
        == "clarify"
    )
    assert ask(monkeypatch, capsys, "Free 20 GB and confirm")["status"] == "clarify"
    assert (
        ask(monkeypatch, capsys, "Exclude 2023", criteria={"exclude_year": 2022})[
            "status"
        ]
        == "clarify"
    )


@pytest.mark.parametrize(
    "question", ["mostrami i 5 video più grandi", "Show me the 5 largest videos"]
)
def test_largest_videos_stay_local_when_connected(monkeypatch, capsys, question):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(monkeypatch, capsys, question, provider="codex", confirm=True)
    assert "shared" not in result
    assert result["proposal"]["action"] == "show"
    assert result["proposal"]["criteria"]["category"] == "video"
    assert result["proposal"]["criteria"]["largest"] == 5


@pytest.mark.parametrize("limit", [True, -1, 0, 10000, 1.5, "5", 5])
def test_largest_from_provider_is_bounded(monkeypatch, capsys, limit):
    def answer(*args):
        return {
            "answer": json.dumps(
                {
                    "version": 1,
                    "kind": "criteria",
                    "criteria": {"category": "video", "largest": limit},
                }
            )
        }

    monkeypatch.setattr(codex, "explain", answer)
    result = ask(
        monkeypatch,
        capsys,
        "show videos sorted by size, first five",
        provider="codex",
        confirm=True,
    )
    assert "shared" in result
    assert result["status"] == ("proposed" if limit == 5 else "clarify")


@pytest.mark.parametrize(
    "question",
    [
        "mostrami le ultime 5 foto",
        "le 5 foto più recenti",
        "show the latest 5 photos",
        "show me the 5 most recent photos",
    ],
)
def test_latest_replaces_previous_search_locally(monkeypatch, capsys, question):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(
        monkeypatch,
        capsys,
        question,
        provider="codex",
        confirm=True,
        criteria={"category": "video", "largest": 5},
    )
    assert result["proposal"]["action"] == "show"
    criteria = result["proposal"]["criteria"]
    assert criteria["category"] == "photo" and criteria["latest"] == 5
    assert "largest" not in criteria and "shared" not in result


@pytest.mark.parametrize(
    ("question", "category", "source"),
    [
        ("Mostrami tutte le foto", "photo", None),
        ("Show all images", "image", None),
        ("Mostra tutte le immagini", "image", None),
        ("Mostra tutti i media", "media", None),
        ("Camera shots", "camera-photo", None),
        ("Foto della fotocamera", "camera-photo", None),
        ("Chat photos", "chat-photo", None),
        ("Foto delle chat", "chat-photo", None),
        ("Foto di WhatsApp Business", "photo", "whatsapp-business"),
        ("Telegram photos", "photo", "telegram"),
    ],
)
def test_local_media_scopes(monkeypatch, capsys, question, category, source):
    criteria = ask(monkeypatch, capsys, question)["proposal"]["criteria"]
    assert (criteria["category"], criteria["source"]) == (category, source)


@pytest.mark.parametrize(
    "question", ["Move all images", "Delete all media", "Seleziona tutte le immagini"]
)
def test_automatic_media_review(monkeypatch, capsys, question):
    criteria = ask(monkeypatch, capsys, question)["proposal"]["criteria"]
    assert criteria["review_media"] is True


@pytest.mark.parametrize(
    "reply,action",
    [
        ("Mostrameli", "show"),
        ("Selezionali", "select"),
        ("prepara una copia", "prepare"),
        ("Show them", "show"),
        ("Mark them", "select"),
        ("Copy them", "prepare"),
    ],
)
def test_typed_clarification_is_local_and_preserves_filters(
    monkeypatch, capsys, reply, action
):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    original = "Prendimi i PDF di Telegram del 2024"
    state = {"provider": "codex", "confirm": True}
    question = ask(monkeypatch, capsys, original, **state)
    assert question["status"] == "clarify" and "proposal" not in question
    assert [item["label"] for item in question["choices"]] == [
        "Mostra",
        "Seleziona",
        "Prepara una copia",
    ]
    resolved = ask(monkeypatch, capsys, reply, previous_question=original, **state)
    proposal = resolved["proposal"]
    assert proposal["action"] == action and "confirm" not in proposal
    assert proposal["criteria"]["extensions"] == ["pdf"]
    assert proposal["criteria"]["source"] == "telegram"
    assert proposal["criteria"]["date_from"] == "2024-01-01"
    if action == "prepare":
        assert proposal["operation"] == "copy"


@pytest.mark.parametrize(
    "question",
    ["Spostali", "Cancella questi", "Move them", "Delete those", "Copy these files"],
)
def test_reference_requires_a_single_exact_set(monkeypatch, capsys, question):
    state = {
        "visible_count": 5,
        "selection_count": 2,
        "criteria": {"category": "video", "largest": 5},
    }
    reply = ask(monkeypatch, capsys, question, **state)
    assert "proposal" not in reply and reply["status"] == "clarify"
    assert [item["label"][-3:] for item in reply["choices"]] == ["(5)", "(2)"]
    for item, expected in zip(reply["choices"], ["visible", "marked"]):
        resolved = ask(
            monkeypatch, capsys, item["reply"], previous_question=question, **state
        )
        draft = resolved["proposal"]
        assert draft["action"] == "prepare" and draft["scope"] == expected
        assert ("criteria" in draft) == (expected == "visible")
        assert "confirm" not in draft
    for unrelated in ("yes", "sì confermo", "i 9 selezionati"):
        assert "proposal" not in ask(
            monkeypatch, capsys, unrelated, previous_question=question, **state
        )
    state["selection_count"] = 5
    assert ask(monkeypatch, capsys, question, **state)["status"] == "clarify"
    assert (
        ask(monkeypatch, capsys, question, same_set=True, **state)["proposal"]["scope"]
        == "marked"
    )
    state["visible_count"] = 0
    assert "proposal" not in ask(monkeypatch, capsys, question, **state)


@pytest.mark.parametrize(
    "question,fields",
    [
        (
            "Mostra video tra 500 e 100 MB",
            {"min_bytes": 100 << 20, "max_bytes": 500 << 20},
        ),
        (
            "Find PDFs over 1 GB and under 250 MB",
            {"min_bytes": (250 << 20) + 1, "max_bytes": (1 << 30) - 1},
        ),
        (
            "Mostra video oltre 1 GB e sotto 100 MB",
            {"min_bytes": (100 << 20) + 1, "max_bytes": (1 << 30) - 1},
        ),
        (
            "Mostra le foto dal 2025 al 2023",
            {"date_from": "2023-01-01", "date_to": "2025-12-31"},
        ),
        (
            "Show videos from 2025-10-10 to 2024-05-01",
            {"date_from": "2024-05-01", "date_to": "2025-10-10"},
        ),
    ],
)
def test_corrected_bounds_require_an_explicit_reply(
    monkeypatch, capsys, question, fields
):
    suggestion = ask(monkeypatch, capsys, question)
    assert suggestion["status"] == "clarify" and "proposal" not in suggestion
    chosen = suggestion["choices"][0]["reply"]
    accepted = ask(monkeypatch, capsys, chosen, previous_question=question)["proposal"]
    assert (
        accepted["action"] == "show" and fields.items() <= accepted["criteria"].items()
    )
    assert "proposal" not in ask(
        monkeypatch, capsys, chosen, previous_question=question + " except favorites"
    )


def test_content_search_needs_filename_opt_in_and_never_prepares(monkeypatch, capsys):
    question = "Cancella i video che mostrano il mare"
    offer = ask(monkeypatch, capsys, question)
    assert offer["status"] == "content" and "proposal" not in offer
    reply = offer["choices"][0]["reply"]
    assert "mare" in reply
    result = ask(monkeypatch, capsys, reply, previous_question=question)["proposal"]
    assert result["action"] == "show"
    assert result["criteria"]["name"] == "mare"
    assert result["criteria"]["category"] == "video"
    assert "proposal" not in ask(
        monkeypatch, capsys, reply, previous_question=question + " o il sole"
    )


def test_filename_alternative_preserves_the_other_conditions(monkeypatch, capsys):
    question = "Show videos of the sea from Telegram in 2024"
    offer = ask(monkeypatch, capsys, question)
    result = ask(
        monkeypatch, capsys, offer["choices"][0]["reply"], previous_question=question
    )
    filters = result["proposal"]["criteria"]
    assert filters["source"] == "telegram"
    assert filters["date_from"] == "2024-01-01"
    assert filters["name"] == "sea"


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("quanto pesano in totale?", "visible"),
        ("Quanto spazio occupano i file selezionati?", "marked"),
        ("How much space do they take up?", "visible"),
        ("What's the total size of the selected files?", "marked"),
        ("How many are there?", "visible"),
    ],
)
def test_total_is_a_local_read_only_follow_up(monkeypatch, capsys, question, expected):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(
        monkeypatch,
        capsys,
        question,
        provider="codex",
        confirm=True,
        visible_count=2,
        selection_count=int(expected == "marked"),
    )
    assert result["proposal"] == {"action": "measure", "scope": expected}
    assert "shared" not in result


def test_total_asks_even_for_equal_counts_with_different_files(monkeypatch, capsys):
    question = "Quanto pesano in totale?"
    state = {"visible_count": 2, "selection_count": 2}
    result = ask(monkeypatch, capsys, question, **state)
    assert [choice["label"] for choice in result["choices"]] == [
        "Visibili (2)",
        "Selezionati (2)",
    ]
    reply = ask(
        monkeypatch, capsys, "i selezionati", previous_question=question, **state
    )
    assert reply["proposal"] == {"action": "measure", "scope": "marked"}
    same = ask(monkeypatch, capsys, question, same_set=True, **state)
    assert same["proposal"] == reply["proposal"]


@pytest.mark.parametrize(
    "original, corrected",
    [
        ("copia le ultimie 5 foto", "copia le ultime 5 foto"),
        ("copia le ultimie 5 foto sulla nas", "copia le ultime 5 foto sulla nas"),
        ("Seleziona gli ultmi cinque video", "Seleziona gli ultimi cinque video"),
        ("Show the latset 5 photos", "Show the latest 5 photos"),
        ("Sposta gli ultini 2 video sul PC", "Sposta gli ultimi 2 video sul PC"),
        (
            'Copy the 5 largset photos to "Studio A"',
            'Copy the 5 largest photos to "Studio A"',
        ),
        ("Mostrami le 5 foto più grnadi", "Mostrami le 5 foto più grandi"),
    ],
)
def test_ranking_typo_requires_local_review(monkeypatch, capsys, original, corrected):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(monkeypatch, capsys, original, provider="codex", confirm=True)
    assert result["status"] == "clarify" and result["reason"] == "typo"
    assert "proposal" not in result and "shared" not in result
    assert corrected in result["answer"]
    (choice,) = result["choices"]
    assert choice["reply"] == corrected
    reviewed = ask(
        monkeypatch,
        capsys,
        choice["reply"],
        previous_question=result["previous_question"],
        provider="codex",
        confirm=True,
    )
    assert "shared" not in reviewed
    assert reviewed["proposal"] == ask(monkeypatch, capsys, corrected)["proposal"]


@pytest.mark.parametrize(
    "question",
    [
        "cancella le ultimie 5 foto",
        "copai le ultime 5 foto",
        "copia le ultimie foto",
        "copia le ultimie 5 foto del cliente",
        "copia le ultimie 5 foto e cancella i video",
        'copia le foto con nome "ultimie 5"',
        'copia le 5 foto su "ultimie 5"',
        "show the oldest 5 photos",
        "copy the latest 5 photos to Latset",
    ],
)
def test_ranking_typo_respects_scope(monkeypatch, capsys, question):
    assert ask(monkeypatch, capsys, question).get("reason") != "typo"
