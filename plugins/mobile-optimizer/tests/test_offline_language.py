"""Submit everyday questions through the CLI with a connected provider."""

import pytest
from mobopt.assistant import claude, codex
from test_proposals import ask


@pytest.fixture(params=["codex", "claude"])
def offline(request, monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        pytest.fail("A local request must not contact a provider")

    for provider in (codex, claude):
        monkeypatch.setattr(provider, "explain", forbidden)

    def submit(question, **state):
        result = ask(
            monkeypatch, capsys, question, provider=request.param, confirm=True, **state
        )
        assert "shared" not in result
        return result

    return submit


@pytest.mark.parametrize(
    "question, action, fields",
    [
        ("Mostami le ultime cinque foto", "show", {"category": "photo", "latest": 5}),
        (
            "Shwo the 3 biggest Telegram videos under 2 MB, please",
            "show",
            {
                "category": "video",
                "source": "telegram",
                "largest": 3,
                "max_bytes": (2 << 20) - 1,
            },
        ),
        (
            "Mosrtami i file GPX di WhatsApp Business sopra 40 KB",
            "show",
            {
                "extensions": ["gpx"],
                "source": "whatsapp-business",
                "min_bytes": (40 << 10) + 1,
            },
        ),
        (
            "Can you list the newest 4 screenshots from April 2025?",
            "show",
            {
                "category": "screenshot",
                "latest": 4,
                "date_from": "2025-04-01",
                "date_to": "2025-04-30",
            },
        ),
        (
            "Potresti selezionarmi i documenti del 2023 sotto 512 KiB?",
            "select",
            {
                "category": "document",
                "date_from": "2023-01-01",
                "max_bytes": (512 << 10) - 1,
            },
        ),
        (
            'Keep only files named "delete everything.pdf" over 0 bytes',
            "narrow",
            {"name": "delete everything.pdf", "exact_name": True, "min_bytes": 1},
        ),
        (
            "Ci sono dei video di Telegram tra 10 e 20 MB?",
            "show",
            {
                "category": "video",
                "source": "telegram",
                "min_bytes": 10 << 20,
                "max_bytes": 20 << 20,
            },
        ),
        (
            "Please show the five latest WhatsApp photos",
            "show",
            {"source": "whatsapp", "category": "photo", "latest": 5},
        ),
        (
            "Ci sono PDF su WhatsApp?",
            "show",
            {"extensions": ["pdf"], "source": "whatsapp"},
        ),
        (
            "Which three photos use the most storage?",
            "show",
            {"category": "photo", "largest": 3},
        ),
        ("Quanti PDF ho sul telefono?", "total", {"extensions": ["pdf"]}),
        ("Quanto spazio occupa WhatsApp?", "total", {"source": "whatsapp"}),
        (
            "How much space do my WhatsApp videos take up?",
            "total",
            {"source": "whatsapp", "category": "video"},
        ),
        (
            "Selezionami i video piu grandi di 1 GB",
            "select",
            {"category": "video", "min_bytes": (1 << 30) + 1},
        ),
        (
            "Filtra i video da WhatsApp sopra 1,5 GB",
            "narrow",
            {"source": "whatsapp", "category": "video", "min_bytes": (3 << 29) + 1},
        ),
        (
            "Find the 3 largest files over 5 bytes",
            "show",
            {"largest": 3, "min_bytes": 6},
        ),
        (
            "Select the 2 biggest videos under 1 MiB",
            "select",
            {"category": "video", "max_bytes": (1 << 20) - 1, "largest": 2},
        ),
        (
            "Filter by videos at least 250KB",
            "narrow",
            {"category": "video", "min_bytes": 250 << 10},
        ),
        (
            "Fammi vedere le 5 foto piu recenti di WhatsApp del 2024",
            "show",
            {
                "category": "photo",
                "latest": 5,
                "source": "whatsapp",
                "date_basis": "app-file",
                "date_from": "2024-01-01",
                "date_to": "2024-12-31",
            },
        ),
        (
            "Select the screen shots from February 2024",
            "select",
            {
                "category": "screenshot",
                "date_from": "2024-02-01",
                "date_to": "2024-02-29",
            },
        ),
        ("Mostra tutte le foto tranne gli screenshot", "show", {"category": "photo"}),
        (
            'Show videos with "select all" in the name from 2024',
            "show",
            {
                "category": "video",
                "name": "select all",
                "exact_name": False,
                "date_from": "2024-01-01",
            },
        ),
        (
            "Cerca i PDF chiamati “non spostare” di Telegram sopra 1 MB",
            "show",
            {
                "extensions": ["pdf"],
                "source": "telegram",
                "min_bytes": (1 << 20) + 1,
                "name": "non spostare",
                "exact_name": True,
            },
        ),
    ],
)
def test_composed_local_criteria(offline, question, action, fields):
    proposal = offline(question)["proposal"]
    assert proposal["action"] == action
    assert fields.items() <= proposal["criteria"].items()
    assert "confirm" not in proposal


@pytest.mark.parametrize(
    "question, operation, alias, fields",
    [
        ("spostami tutte le foto sulla nas", "move", "nas", {"category": "photo"}),
        ("sposta tutte le foto sul NAS", "move", "NAS", {"category": "photo"}),
        ("Move all photos to the NAS", "move", "NAS", {"category": "photo"}),
        (
            "Sposta le foto del 2024 sul NAS",
            "move",
            "NAS",
            {"category": "photo", "date_from": "2024-01-01", "date_to": "2024-12-31"},
        ),
        (
            "Move all 2024 photos to the NAS",
            "move",
            "NAS",
            {"category": "photo", "date_from": "2024-01-01", "date_to": "2024-12-31"},
        ),
        (
            "Puoi spostarmi le foto del 2024 tranne luglio?",
            "move",
            None,
            {"category": "photo", "date_from": "2024-01-01", "exclude_month": 7},
        ),
        (
            'Prepare a copy of the latest 5 photos to "My Archive"',
            "copy",
            "My Archive",
            {"category": "photo", "latest": 5},
        ),
        (
            "Copia i video sul disco esterno",
            "copy",
            "disco esterno",
            {"category": "video"},
        ),
        (
            "Prepara una copia dei PDF di WhatsApp sotto 150 KB",
            "copy",
            None,
            {"extensions": ["pdf"], "source": "whatsapp", "max_bytes": (150 << 10) - 1},
        ),
    ],
)
def test_no_implicit_destination_or_approval(
    offline, question, operation, alias, fields
):
    proposal = offline(question)["proposal"]
    assert proposal["action"] == "prepare" and proposal["operation"] == operation
    assert proposal.get("destination_alias") == alias
    assert fields.items() <= proposal["criteria"].items()
    assert proposal.get("destination_kind") == (
        "network" if alias in ("NAS", "nas") else None
    )
    assert set(proposal) <= {
        "action",
        "operation",
        "criteria",
        "destination_alias",
        "destination_kind",
    }


@pytest.mark.parametrize(
    "question",
    [
        "Non spostare i video",
        "Don't delete my photos",
        "Sposta tutte le foto del 2024 tranne le preferite",
        "Sposta tutte le foto del 2024 tranne il 2024",
        "Copy the photos to the NAS except the newest",
        "Move photos to the NAS or to the external drive",
        "Show videos over 3",
        "Show videos over 1 G",
        "Mostra i video sopra 2 GB e sopra 3 GB",
        "Find photos from 2024-02-31",
        "Find videos from 2023 and 2024",
        "Select the 0 latest photos",
        "Spostta le foto sul NAS",
        "Copiia le immagini sul disco di rete",
        "Copia i file sul NAS e poi cancella tutto",
        "Show the 3 biggest and 2 newest videos",
        "Sposta le foto sul NAS tranne quelle di famiglia",
        "Select or delete the screenshots",
        "Mostra le foto del 2024 senza WhatsApp",
    ],
)
def test_ambiguous_or_unsupported_conditions_remain_unresolved(offline, question):
    result = offline(question)
    assert result["status"] == "clarify"
    assert "proposal" not in result


def test_pronouns_keep_an_explicit_destination_through_clarification(offline):
    original = "Spostamele sul NAS"
    state = {
        "criteria": {"category": "photo"},
        "selection_count": 1,
        "visible_count": 2,
    }
    assert offline(original, **state)["status"] == "clarify"
    reply = offline("selezionate", previous_question=original, **state)
    assert reply["proposal"] == {
        "action": "prepare",
        "operation": "move",
        "scope": "marked",
        "destination_alias": "NAS",
        "destination_kind": "network",
    }


def test_filename_alternative_requires_an_explicit_choice(offline):
    question = "Mostrami le foto del mare"
    offer = offline(question)
    assert offer["status"] == "content" and "proposal" not in offer
    reply = offline(offer["choices"][0]["reply"], previous_question=question)
    assert reply["proposal"]["action"] == "show"
    assert reply["proposal"]["criteria"]["name"] == "mare"


def test_fractional_thresholds_after_explicit_correction(offline):
    original = "Find videos at least 1.2 KB and under 1.1 KB"
    correction = offline(original)
    assert correction["status"] == "clarify" and "proposal" not in correction
    reply = offline(correction["choices"][0]["reply"], previous_question=original)
    criteria = reply["proposal"]["criteria"]
    assert criteria["min_bytes"] == 1127 and criteria["max_bytes"] == 1228


def test_quoted_name_whitespace_and_qualifiers_remain_local(offline):
    result = offline('Move videos named "two  spaces" over 3 bytes to the NAS')
    draft = result["proposal"]
    assert draft["criteria"]["name"] == "two  spaces"
    assert draft["criteria"]["min_bytes"] == 4
    assert draft["destination_alias"] == "NAS"


@pytest.mark.parametrize(
    "question,order",
    [
        ("Quali sono i file più grandi?", "largest"),
        ("Show recent WhatsApp photos", "latest"),
    ],
)
def test_missing_rank_count_is_not_guessed(offline, question, order):
    prompt = offline(question)
    assert prompt["status"] == "clarify" and "proposal" not in prompt
    reply = offline("7", previous_question=question)["proposal"]
    assert reply["action"] == "show"
    assert reply["criteria"][order] == 7
    if order == "latest":
        assert reply["criteria"]["source"] == "whatsapp"


def test_explicit_chat_capture_date_and_no_widening(offline):
    for text in (
        "Sposta le foto WhatsApp scattate nel 2024 sul NAS",
        "Move WhatsApp photos taken in 2024 to the NAS",
    ):
        result = offline(text)
        assert result["proposal"]["criteria"]["date_basis"] == "capture"
    result = offline(
        "Show only videos over 1 GB",
        criteria={"category": "video", "min_bytes": 2 << 30},
    )
    assert result["status"] == "clarify"


def test_copy_recorded_videos_to_nas_replaces_image_criteria(offline):
    first = offline("Copia le 5 immagini più grandi")["proposal"]["criteria"]
    assert first["category"] == "image" and first["largest"] == 5
    for question in (
        "copia gli ultimi 2 video registrati sulla NAS",
        "Copia gli ultimi due filmati registrati sul NAS",
        "Copy the last 2 recorded videos to the NAS",
    ):
        result = offline(question, criteria=first, selection_count=5)
        assert result["status"] == "proposed"
        draft = result["proposal"]
        assert draft["action"] == "prepare" and draft["operation"] == "copy"
        assert draft["destination_alias"] == "NAS"
        criteria = draft["criteria"]
        assert criteria["category"] == "video" and criteria["latest"] == 2
        assert criteria["source"] == "camera" and criteria["date_basis"] == "capture"
        assert "largest" not in criteria
    for question in (
        "Copia gli ultimi 2 video registrati ieri sulla NAS",
        "Copia gli ultimi 2 video registrati su WhatsApp sulla NAS",
        "Copia gli ultimi 2 video non registrati sulla NAS",
    ):
        assert "proposal" not in offline(question)


@pytest.mark.parametrize(
    "destination", ["PC", "disco di rete", "Archivio Blu", "Portatile-2", "NAS Studio"]
)
def test_copy_destination_is_an_unverified_label(offline, destination):
    request = f"Copia le 2 immagini più grandi sul {destination}"
    draft = offline(request)["proposal"]
    assert draft["action"] == "prepare" and draft["operation"] == "copy"
    assert draft["destination_alias"] == destination
    assert draft["criteria"]["largest"] == 2
    assert draft["criteria"]["category"] == "image"


def test_quoted_generic_label_selects_a_name_instead_of_a_kind(offline):
    draft = offline('Copy the videos to "NAS"')["proposal"]
    assert draft["destination_alias"] == "NAS" and "destination_kind" not in draft
    assert (
        offline("Copy the videos to my network share")["proposal"]["destination_kind"]
        == "network"
    )
    assert (
        offline("Copia i video sulla mia unità di rete")["proposal"]["destination_kind"]
        == "network"
    )


def test_copy_to_folder_needs_files_and_never_uses_the_entire_view(offline):
    for text, name in (
        ("Copia sul disco di rete", "disco di rete"),
        ("Copy to the network drive", "network drive"),
        ("Copia sul PC", "PC"),
    ):
        result = offline(text, visible_count=100)
        assert result["status"] == "clarify" and "proposal" not in result
        assert offline(result["choices"][0]["reply"], previous_question=text)[
            "proposal"
        ] == {"action": "navigate", "view": "files"}
        draft = offline(text, selection_count=2, visible_count=2, same_set=True)[
            "proposal"
        ]
        assert draft == dict(
            action="prepare",
            operation="copy",
            scope="marked",
            destination_alias=name,
            destination_kind="computer" if name == "PC" else "network",
        )


@pytest.mark.parametrize("text", ["Copia sul PC", "Copia questi sul PC"])
@pytest.mark.parametrize("count", [2, 3])
def test_implicit_copy_compares_file_versions_and_keeps_destination(
    offline, text, count
):
    state = dict(selection_count=count, visible_count=2, same_set=False)
    prompt = offline(text, **state)
    assert prompt["status"] == "clarify"
    assert [choice["label"] for choice in prompt["choices"]] == [
        "Visibili (2)",
        f"Selezionati ({count})",
    ]
    for choice, scope in zip(prompt["choices"], ("visible", "marked")):
        result = offline(choice["reply"], previous_question=text, **state)["proposal"]
        assert result["scope"] == scope
        assert result["operation"] == "copy"
        assert result["destination_alias"] == "PC"
    assert "proposal" not in offline(text, selection_count=count, visible_count=0)


@pytest.mark.parametrize(
    "tail",
    [
        "Archivio o Studio",
        "Archivio tranne ieri",
        "2024",
        "ieri",
        "Archivio ed elimina tutto",
        "Archivio/video",
        "PC senza screenshot",
        "PC e sposta i PDF",
        "PC solo video",
        "PC di ottobre",
        "WhatsApp",
        "PC da ieri",
        "PC non ora",
        "PC oltre 12 MB",
    ],
)
def test_destination_never_swallows_conditions(offline, tail):
    assert "proposal" not in offline(f"Copia le 2 immagini più grandi sul {tail}")


@pytest.mark.parametrize(
    "question, category, first, last",
    [
        (
            "copia le immagini di novembre 2026 sul pc",
            "image",
            "2026-11-01",
            "2026-11-30",
        ),
        ("Mostrami le foto di febbraio 2024", "photo", "2024-02-01", "2024-02-29"),
        ("Seleziona i video di dicembre 2025", "video", "2025-12-01", "2025-12-31"),
        ("Show photos of April 2025", "photo", "2025-04-01", "2025-04-30"),
    ],
)
def test_media_month_is_a_date_not_a_subject(offline, question, category, first, last):
    proposal = offline(question, criteria={"category": "video", "largest": 5})[
        "proposal"
    ]
    fields = proposal["criteria"]
    assert fields["category"] == category and "largest" not in fields
    assert (fields["date_from"], fields["date_to"]) == (first, last)
    if question.startswith("copia"):
        assert proposal["operation"] == "copy" and proposal["destination_alias"] == "pc"


def test_media_month_without_year_never_widens_a_copy(offline):
    for text in (
        "Copia le immagini di novembre sul pc",
        "Copy videos of March",
        "Mostra le foto di maggio e giugno 2024",
    ):
        result = offline(text)
        assert result["status"] == "clarify" and "proposal" not in result


@pytest.mark.parametrize(
    "question, alias, fields",
    [
        (
            "Sul PC, puoi copiarmi le cinque immagini più grandi di marzo 2024?",
            "PC",
            {"category": "image", "largest": 5, "date_to": "2024-03-31"},
        ),
        (
            "Could you copy to my computer the five biggest images from March 2024?",
            "computer",
            {"category": "image", "largest": 5, "date_from": "2024-03-01"},
        ),
        (
            "Copia sul disco di rete i tre filmati registrati più di recente oltre 5 MB",
            "disco di rete",
            {
                "category": "video",
                "latest": 3,
                "source": "camera",
                "date_basis": "capture",
                "min_bytes": (5 << 20) + 1,
            },
        ),
        (
            "Copy to the network drive the two most recently recorded videos",
            "network drive",
            {
                "category": "video",
                "latest": 2,
                "source": "camera",
                "date_basis": "capture",
            },
        ),
        (
            "Mi copi sul mio PC i PDF di Telegram del 2024 tranne luglio?",
            "PC",
            {
                "extensions": ["pdf"],
                "source": "telegram",
                "date_from": "2024-01-01",
                "date_to": "2024-12-31",
                "exclude_month": 7,
            },
        ),
    ],
)
def test_transfers_compose_independent_slots(offline, question, alias, fields):
    proposal = offline(question)["proposal"]
    assert proposal["action"] == "prepare" and proposal["operation"] == "copy"
    assert proposal["destination_alias"] == alias
    assert fields.items() <= proposal["criteria"].items()


@pytest.mark.parametrize(
    "question",
    [
        "Quali sono i quattro video che si mangiano più memoria?",
        "Show me the four videos taking up the most space",
        "Show the top four videos by size",
    ],
)
def test_file_ranking_is_not_capacity(offline, question):
    proposal = offline(question)["proposal"]
    assert proposal["action"] == "show"
    assert proposal["criteria"]["largest"] == 4


@pytest.mark.parametrize(
    "question, reason",
    [
        ("Copia sul PC le foto di agosto", "incomplete"),
        ("Show the largest videos", "incomplete"),
        ("Which files occupy the most space?", "incomplete"),
        ("Show videos over 3 MB and over 9 MB", "incompatible"),
        ("Copia i due video più grandi 4", "incompatible"),
        ("Show the three largest and two latest videos", "incompatible"),
        ("Mostra le foto del mare", "unsupported"),
        ("Copia le immagini spettacolari", "unfamiliar"),
        ("Tell me a joke", "unrelated"),
    ],
)
def test_reason_keeps_questions_distinct(offline, question, reason):
    result = offline(question)
    assert result["reason"] == reason
    assert "proposal" not in result


def test_destination_words_inside_a_literal_are_not_a_target(offline):
    draft = offline('Copy files named "flight to PC in May.pdf"')["proposal"]
    assert "destination_alias" not in draft
    assert draft["criteria"]["name"] == "flight to PC in May.pdf"


def test_inclusive_dates_and_strict_size_hold_together(offline):
    proposal = offline(
        "Copy to the PC the two largest videos between 2024-01-01 and 2024-01-02 over 8 bytes"
    )["proposal"]
    assert proposal["destination_alias"] == "PC"
    assert {
        "category": "video",
        "largest": 2,
        "date_from": "2024-01-01",
        "date_to": "2024-01-02",
        "min_bytes": 9,
    }.items() <= proposal["criteria"].items()
