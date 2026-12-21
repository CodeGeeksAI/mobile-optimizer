"""Resolve a historical display locally. Never interpret old questions as instructions."""

import json
import re

from mobopt.android.file_filters import Criteria
from mobopt.assistant.disclosure import BLOCKED
from mobopt.errors import OptimizerError
from mobopt.render import Report
from mobopt.selection import measured, valid_id

MAX_VIEWS = 20
MAX_FILES = 50_000


def validate(view):
    """Only inert criteria and phone-bound references. No path, marks or plan."""
    try:
        if not isinstance(view, dict) or set(view) != {"criteria", "files"}:
            raise ValueError
        criteria = Criteria(**view["criteria"])
        if len(criteria.name) > 1600 or BLOCKED.search(criteria.name):
            raise ValueError
        files = view["files"]
        if not isinstance(files, list) or len(files) > MAX_FILES:
            raise ValueError
        seen = set()
        for item in files:
            if (
                not isinstance(item, dict)
                or set(item) != {"id", "size", "modified"}
                or not valid_id(item["id"])
                or not measured(item["size"])
                or not measured(item["modified"])
                or item["id"] in seen
            ):
                raise ValueError
            seen.add(item["id"])
        return dict(criteria=criteria.report(), files=files)
    except (TypeError, ValueError, AttributeError) as exc:
        raise OptimizerError(
            "save only the criteria and exact file references"
        ) from exc


def summary(view, number):
    criteria = view["criteria"]
    return dict(
        number=number,
        count=len(view["files"]),
        category=criteria["category"],
        extensions=criteria.get("extensions", []),
    )


def reference(question):
    text = " ".join(question.casefold().strip(" .?!").split())
    match = re.fullmatch(
        r"(?:(?:go back to|return to|reopen|revisit|show me again|torna a|torna|riapri|rimostrami)"
        r" (?:the |alla |ai |alle |la |i |le )?(.+)|"
        r"(?:show |mostra(?:mi)? )?(?:the |la |i )?"
        r"((?:previous|earlier|last) (?:results|view|search)|risultati (?:precedenti|di prima)|"
        r"(?:vista|ricerca) precedente|(?:view|vista) #?[0-9]+))",
        text,
    )
    return (match[1] or match[2]) if match else None


def resolve(question, target, summaries):
    # A local index lookup needs no prior exchanges. Only the matching view's
    # number or three short, numeric alternatives reach the reply. Zero model
    # tokens even with no remaining provider allowance.
    it = bool(
        re.search(
            r"\b(torna|vista|riapri|rimostrami|ricerca|risultati)\b", question, re.I
        )
    )
    number = re.fullmatch(r"(?:view|vista|search|ricerca) #?([0-9]+)", target)
    if number:
        matches = [item for item in summaries if item["number"] == int(number[1])]
    elif target in {
        "previous results",
        "previous view",
        "previous search",
        "risultati precedenti",
        "risultati di prima",
        "vista precedente",
        "ricerca precedente",
    }:
        matches = summaries[-2:-1]
    elif target in {
        "last view",
        "last search",
        "last results",
        "ultima ricerca",
        "ultima vista",
    }:
        matches = summaries[-1:]
    elif target in {"earlier results", "earlier view", "earlier search"}:
        matches = summaries[:-1]
    else:
        categories = {
            "video": "video",
            "videos": "video",
            "photos": "photo",
            "foto": "photo",
            "images": "image",
            "immagini": "image",
            "screenshots": "screenshot",
            "screenshot": "screenshot",
            "documents": "document",
            "documenti": "document",
        }
        term = re.sub(r" (?:di prima|results|search)$", "", target).removeprefix(".")
        extension = "pdf" if term == "pdfs" else term
        matches = [
            item
            for item in summaries
            if (term in categories and categories[term] == item["category"])
            or extension in item["extensions"]
        ]
    if len(matches) == 1:
        number = matches[0]["number"]
        return Report(
            "Local view",
            notes=[f"Recheck view {number} against this phone before displaying it."],
            data=dict(status="revisit", number=number),
        )
    if matches:
        options = ", ".join(
            f"#{item['number']} ({item['count']})" for item in matches[-3:]
        )
        answer = (
            f"Quale vista vuoi riaprire? {options}. Scrivi «Torna alla vista N»."
            if it
            else f"Which view should I reopen? {options}. Type “Return to view N”."
        )
    else:
        answer = (
            "Non trovo quella vista. Vuoi scegliere una vista dalla cronologia o ripetere la ricerca?"
            if it
            else "I can’t find that view. Choose one from history or run the search again?"
        )
    return Report(
        "Local view", notes=[answer], data=dict(status="answered", answer=answer)
    )


def temporary(items):
    if not isinstance(items, list) or len(items) > MAX_VIEWS:
        raise OptimizerError("use at most 20 temporary view summaries")
    for item in items:
        if (
            not isinstance(item, dict)
            or set(item) != {"number", "count", "category", "extensions"}
            or not measured(item["number"])
            or not measured(item["count"])
        ):
            raise OptimizerError("provide only a temporary view summary")
        Criteria(category=item["category"], extensions=item["extensions"])
    return items


def lookup(db, serial, thread, turn, target):
    rows = db.execute(
        "SELECT summary FROM views WHERE serial=? AND id=? ORDER BY number",
        (serial, thread),
    )
    summaries = [json.loads(row[0]) for row in rows] + turn.get("views", [])
    result = resolve(turn["question"], target, summaries[-MAX_VIEWS:])
    if result.data["status"] == "revisit":
        row = db.execute(
            "SELECT snapshot FROM views WHERE serial=? AND id=? AND number=?",
            (serial, thread, result.data["number"]),
        ).fetchone()
        if row:
            result.data["view"] = validate(json.loads(row[0]))
    return result
