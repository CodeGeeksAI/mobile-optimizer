"""Turn text into editable criteria. Nothing here opens a device or a plan."""

from __future__ import annotations

import json
import re
from dataclasses import replace

from mobopt.android.file_filters import CATEGORIES, SOURCES, Criteria
from mobopt.errors import OptimizerError
from mobopt.assistant import space_goal

INSTRUCTION = (
    "Translate a file search into one JSON object only. No tools. "
    'Return {"action":"show","criteria":{"category":"video","min_bytes":1000000}} '
    "for example. Use select only when explicitly asked to mark files, narrow only "
    "to refine existing results. Allowed filters are category ("
    + ", ".join(CATEGORIES)
    + "), source ("
    + ", ".join(SOURCES)
    + "), date_from and date_to (inclusive YYYY-MM-DD), date_basis "
    "(capture, acquisition, app-file, download, modified or filename), "
    "exclude_month (1 through 12), min_bytes and max_bytes (whole numbers). "
    "Use largest for the N largest matches by size or latest for the N newest by date. "
    "Choose at most one, with N from 1 through 9999. "
    "Omit unspecified fields. For ambiguous, unsupported, content recognition, "
    "filename, message receipt or operation requests, return {}.\n"
)
MONTHS = (
    "january february march april may june july august september october november december",
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre",
)
MONTH = {word: i for names in MONTHS for i, word in enumerate(names.split(), 1)}
CATEGORIES_BY_WORD = {
    "image": (
        "photo",
        "photos",
        "images",
        "pictures",
        "foto",
        "fotografie",
        "immagini",
    ),
    "video": ("video", "videos"),
    "screenshot": ("screenshot", "screenshots", "schermate"),
    "document": ("documents", "documenti"),
    "audio": ("audio",),
    "apk": ("apk",),
}
VERBS = {
    "show": (
        "show me",
        "show",
        "find",
        "browse",
        "mostrami",
        "mostra",
        "trova",
        "cerca",
        "fammi vedere",
    ),
    "select": ("select", "mark", "seleziona", "segna"),
    "narrow": ("keep only", "narrow to", "tieni solo", "mantieni solo"),
    "move": ("move", "sposta"),
    "copy": ("copy", "copia"),
    "delete": ("delete", "elimina", "cancella"),
}
OPERATIONS = {"copy", "move", "delete"}


def proposed(action, **fields):
    return {"status": "proposed", "proposal": {"action": action, **fields}}


def verb(text):
    for action, phrases in VERBS.items():
        for phrase in phrases:
            if text.casefold().startswith(phrase + " "):
                return action, text[len(phrase) + 1 :]
    return "show", text


def literal(text):
    """Only explicit name syntax is a literal. 'With the sea' is not a name."""
    patterns = [
        (
            True,
            r"(?:named(?: exactly)?|with (?:the )?exact (?:file)?name|chiamat[ioe](?: esattamente)?|con (?:il )?nome esatto) (.+)",
        ),
        (
            False,
            r"(?:with|containing|con|che hanno|that have) (.+?) (?:in (?:the |their |its )?(?:file)?name|nel nome(?: del file)?)",
        ),
        (
            False,
            r"(?:(?:whose |with (?:a |the )?)?(?:file)?name (?:contains|containing)|(?:il cui |con (?:il )?)nome (?:che )?contiene|con (?:il )?nome) (.+)",
        ),
    ]
    for exact, pattern in patterns:
        match = re.search(r"\b" + pattern + r"$", text, re.I)
        if match:
            name = match[1].strip()
            if name[:1] in ('"', "'", "“", "«"):
                closing = {'"': '"', "'": "'", "“": "”", "«": "»"}[name[0]]
                if not name.endswith(closing) or closing in name[1:-1]:
                    break
                name = name[1:-1].strip()
            elif " " in name:
                break  # Ask for quotes around multiword names.
            if name and len(name) <= 255 and not re.search(r"[/\\\x00-\x1f]", name):
                return text[: match.start()].strip(), {
                    "name": name,
                    "exact_name": exact,
                }
    return text, {}


def simple_filters(text, fields):
    """Consume the complete phrase or decline it, never drop an unknown condition."""
    words = text.casefold().replace("’", "'").replace("dell'", "").split()
    ignored = (
        "all everything files file the my from in for of during taken only "
        "tutti tutte tutto le i gli mie miei da di del dello della nel nella scattate solo"
    ).split()
    summer = False
    year = None
    for word in words:
        category = next(
            (key for key, names in CATEGORIES_BY_WORD.items() if word in names), None
        )
        if category and "category" not in fields:
            fields["category"] = category
        elif word in ("whatsapp", "telegram", "downloads") and "source" not in fields:
            fields["source"] = word
        elif word in ("summer", "estate") and not summer:
            summer = True
        elif re.fullmatch(r"(?:19|20)[0-9]{2}", word) and not year:
            year = word
        elif word not in ignored:
            return None
    if summer and not year:
        return None
    if year:
        fields.update(
            date_from=year + ("-06-01" if summer else "-01-01"),
            date_to=year + ("-08-31" if summer else "-12-31"),
        )
    if fields.get("source") in {"whatsapp", "telegram"} and year:
        fields["date_basis"] = "app-file"
    return fields


def edit(action, changes, current, *, follow_up=False):
    base = current if follow_up or action == "narrow" else Criteria()
    if "latest" in changes and "largest" not in changes:
        base = replace(base, largest=None)
    elif "largest" in changes and "latest" not in changes:
        base = replace(base, latest=None)
    criteria = replace(base, **changes)
    if action in OPERATIONS:
        return proposed("prepare", operation=action, criteria=criteria.report())
    return proposed(action, criteria=criteria.report())


def combined_request(action, text):
    """Only combine an explicit photo set and screenshots from that same set."""
    if action not in {"move", "copy"}:
        return None
    clauses = re.split(r" (?:and|e|ed) (?:delete|elimina|cancella) ", text)
    if len(clauses) != 2:
        return None
    photos = re.sub(r" (?:to (?:the |a )?nas|sul nas|al nas)$", "", clauses[0])
    fields = simple_filters(photos, {})
    if not fields or set(fields) != {"category", "date_from", "date_to"}:
        return None
    year = fields["date_from"][:4]
    if fields["category"] != "image" or fields["date_from"] != year + "-01-01":
        return None
    screenshots = re.sub(
        r"that year's|of (?:that|the same) year|from (?:that|the same) year"
        r"|(?:di|dello) (?:quell'anno|quello stesso anno|stesso anno)",
        year,
        clauses[1],
    )
    if simple_filters(screenshots, {}) != {**fields, "category": "screenshot"}:
        return None
    return proposed(
        "prepare",
        operation=action,
        criteria=Criteria(**fields).report(),
        delete_category="screenshot",
    )


def local(question, current, count):
    text = " ".join(question.split()).rstrip("?!.")
    low = text.casefold()
    if low in {
        "undo",
        "undo edit",
        "undo last change",
        "annulla",
        "annulla modifica",
        "annulla ultima modifica",
    }:
        return proposed("undo")
    destination = re.sub(
        r"^(?:show(?: me)?|go to|open|mostra(?:mi)?|vai a|apri) (?:lo |la |i |the )?",
        "",
        low,
    )
    for view, labels in {
        "overview": ("overview", "panoramica"),
        "storage": ("storage", "space", "spazio", "memoria"),
        "files": ("files", "file"),
    }.items():
        if destination in labels:
            return proposed("navigate", view=view)

    goal = space_goal.propose(low, current, count)
    if goal:
        return goal
    year = re.fullmatch(
        r"(?:exclude|skip|without|escludi|togli|senza|non includere) (?:(?:the year|il|anche il) )?((?:19|20)\d\d)",
        low,
    )
    if year:
        if (current == Criteria() and not count) or current.exclude_year not in (
            None,
            int(year[1]),
        ):
            return {"status": "clarify"}
        return edit("narrow", {"exclude_year": int(year[1])}, current)
    exclusion = re.fullmatch(
        r"(?:exclude|skip|without|escludi|togli|senza|non includere) (?:(?:the month of|il mese di) )?(\w+)",
        low,
    )
    if exclusion and exclusion[1] in MONTH:
        if (current == Criteria() and not count) or current.exclude_month not in (
            None,
            MONTH[exclusion[1]],
        ):
            return {"status": "clarify"}
        return edit("narrow", {"exclude_month": MONTH[exclusion[1]]}, current)

    action, target = verb(text)
    combined = combined_request(action, target.casefold().replace("’", "'"))
    if combined:
        return combined
    if action == "select" and re.fullmatch(
        r"(?:(?:all|tutti) )?(?:(?:the|gli) )?screenshots? (?:and delete them(?: from (?:my|the) phone)?|e (?:eliminali|cancellali)(?: dal telefono)?)",
        target,
        re.I,
    ):
        action, target = "delete", "screenshots"
    if action in OPERATIONS and re.fullmatch(
        r"(?:these|those|them|the selection|questi|queste|quelli|quelle|la selezione)(?: to the NAS| sul NAS)?",
        target,
        re.I,
    ):
        return proposed("prepare", operation=action) if count else {"status": "clarify"}
    if low in {
        "select all",
        "select matches",
        "seleziona tutto",
        "seleziona tutti",
        "seleziona corrispondenze",
    }:
        return proposed("select", criteria=current.report())
    target, name = literal(target)
    filters = dict(name)
    if action in {"show", "select", "narrow"}:
        for order, pattern in (
            ("largest", r"(?:the )?([0-9]+) (?:largest|biggest) (.+)"),
            ("largest", r"(?:(?:i|le|gli) )?([0-9]+) (.+?) pi[uù] grandi"),
            (
                "latest",
                r"(?:(?:le|gli|i|the) )?(?:ultim[ei]|latest|last|newest|most recent) ([0-9]+) (.+)",
            ),
            ("latest", r"(?:the )?([0-9]+) (?:latest|last|newest|most recent) (.+)"),
            ("latest", r"(?:(?:le|gli|i) )?([0-9]+) (.+?) pi[uù] recenti"),
        ):
            ranked = re.fullmatch(pattern, target, re.I)
            if ranked:
                if not re.fullmatch(r"[1-9][0-9]{0,3}", ranked[1]):
                    return {"status": "clarify"}
                filters[order] = int(ranked[1])
                target = ranked[2]
                break
    fields = simple_filters(target, filters)
    if fields:
        only = re.search(r"\b(only|solo)\b", low)
        return edit(
            action, fields, current, follow_up=action == "select" and bool(only)
        )
    if name or re.search(r'\b(?:name|filename|named|nome|chiamat\w*)\b|["“«]', low):
        return {"status": "clarify"}
    if re.search(
        r"\b(showing|depicting|featuring|pictured|containing|recognize|recognise|content|"
        r"raffiguran\w*|mostrano|si vede|ritraggono|contenuto|mare|sea)\b"
        r"|\b(?:videos?|photos?|images?|pictures?|foto|immagini) (?:with|of|con|che contengono) (?!\d)",
        low,
    ):
        return {"status": "content"}
    if re.search(r"\b(received|sent|ricevut\w*|inviat\w*)\b", low):
        return {"status": "message"}
    if action in OPERATIONS or re.search(
        r"\b(delete|elimina|cancella|move|sposta|copy|copia|confirm|conferma|or|oppure|o)\b",
        low,
    ):
        return {"status": "clarify"}
    if re.search(
        r"\b(storage|space|spazio|memoria|capacity|capacità|free|liber[oi]|explain|spiega\w*)\b",
        low,
    ):
        return proposed("explain")
    if not re.search(
        r"\b(files?|videos?|photos?|images?|screenshots?|foto|immagini|whatsapp|telegram|downloads?|documents?|documenti|audio)\b",
        low,
    ):
        return {"status": "clarify"}
    return None  # The configured provider may translate more complex metadata filters.


def unique_keys(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key")
    return result


def validated_reply(question, reply, current):
    """Treat model output as untrusted. It cannot introduce names or operations."""
    try:
        data = json.loads(reply, object_pairs_hook=unique_keys)
        action, _ = verb(question.strip())
        if (
            not isinstance(data, dict)
            or set(data) != {"action", "criteria"}
            or data["action"] != action
            or action not in {"show", "select", "narrow"}
        ):
            return {"status": "clarify"}
        changes = data["criteria"]
        if (
            not isinstance(changes, dict)
            or not changes
            or not set(changes)
            <= {
                "source",
                "category",
                "date_from",
                "date_to",
                "date_basis",
                "exclude_month",
                "min_bytes",
                "max_bytes",
                "largest",
                "latest",
            }
            or None in changes.values()
            or any(value >= 2**53 for value in changes.values() if type(value) is int)
            or Criteria(**changes) == Criteria()
        ):
            return {"status": "clarify"}
        return edit(
            action,
            changes,
            current,
            follow_up=action == "select"
            and bool(re.search(r"\b(only|solo)\b", question, re.I)),
        )
    except (OptimizerError, ValueError, TypeError, RecursionError):
        return {"status": "clarify"}
