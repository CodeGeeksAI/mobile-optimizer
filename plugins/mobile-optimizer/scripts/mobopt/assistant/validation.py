"""Ground every proposed file filter in the original, local question."""

from __future__ import annotations

import json
import re

from mobopt.android.file_filters import Criteria
from mobopt.assistant import clarifications, proposals
from mobopt.errors import OptimizerError

# The model may segment compound requests. Each segment must be an exact
# quotation in order, and all of the question must be accounted for.
ORDER = re.compile(
    r"\b(?:(?:sorted|ordered|ranked) by (size|date)|ordinat[ie] per (dimensione|data))"
    r"(?: descending| decrescente)?,? (?:first|prim[ie]) (\w+)$"
)
ONLY = re.compile(r"\b(only|solo)\b")


def request(question, current, catalog):
    """Offer exactly one installed action. Names and frozen sets stay local."""
    action, body = proposals.verb(proposals.sentence(question).casefold())
    if action == "show" and current != Criteria() and ONLY.search(body):
        action = "narrow"
    tool = catalog.get(action)
    if (
        action not in {"show", "select", "narrow"}
        or (action == "narrow" and current == Criteria())
        or not tool
        or not tool["available"]
        or "criteria" not in tool["inputs"]
        or proposals.WITHIN_RESULTS.search(body)
    ):
        return None
    return action, body


def instruction(action):
    return (
        "Translate an Android file search to one JSON object. No tools or commands. "
        f'Only action "{action}" is available. Return action and criteria. '
        f"Filters: category ({', '.join(proposals.CATEGORIES_BY_WORD)}), "
        "source (whatsapp, whatsapp-business, telegram, downloads), "
        "date_from, date_to (inclusive YYYY-MM-DD), date_basis (app-file, modified, capture), "
        "exclude_month, exclude_year, min_bytes, max_bytes (inclusive integers, "
        "1 GB = 1073741824 bytes, over 1 GB starts at 1073741825), "
        "largest or latest (1-9999). Use app-file for chat dates unless specified otherwise. "
        "Omit absent filters. For compound searches "
        "also return clauses: split the exact text after the initial verb into "
        "the file description, then individual filters, exclusions and ordering. "
        'For example "videos excluding July sorted by size, first five" gives '
        f'{{"action":"{action}","criteria":{{"category":"video","exclude_month":7,'
        '"largest":5},"clauses":["videos","excluding July","sorted by size, first five"]}. '
        "Preserve every condition. If ambiguous or unsupported return {}.\n"
    )


def unique_keys(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key")
    return result


def segment(text):
    """Check one quoted clause. Unsupported words and reversed ranges fail closed."""
    order = ORDER.search(text)
    if order:
        text = text[: order.start()].rstrip(" ,")
    fields = {}
    if bounded := clarifications.bounds(text):
        text, fields, corrected = bounded
        if corrected:
            return None
    checked = proposals.simple_filters(text, fields)
    if checked is None:
        return None
    if order:
        if "largest" in checked or "latest" in checked:
            return None
        number = order[3]
        if not re.fullmatch(proposals.COUNT, number):
            return None
        rank = (
            "largest" if (order[1] or order[2]) in {"size", "dimensione"} else "latest"
        )
        checked[rank] = int(number) if number.isdigit() else proposals.COUNTS[number]
    return checked


def evidence(body, clauses):
    if not isinstance(clauses, list) or not 1 <= len(clauses) <= 10:
        return None
    if any(not isinstance(part, str) or not part.strip() for part in clauses):
        return None
    parts = [" ".join(part.casefold().split()) for part in clauses]
    if " ".join(parts) != body:
        return None
    fields = {}
    for part in parts:
        clause = segment(part.strip(", "))
        if not clause or fields.keys() & clause.keys():
            return None
        fields.update(clause)
    if "date_basis" in fields and not ("date_from" in fields or "date_to" in fields):
        return None
    if fields.get("source") in {"whatsapp", "whatsapp-business", "telegram"}:
        if "date_from" in fields:
            fields.setdefault("date_basis", "app-file")
    return fields


def validated_reply(request, reply, current):
    """Only locally reconstructed criteria can reach the editable view."""
    action, body = request
    try:
        data = json.loads(reply, object_pairs_hook=unique_keys)
        if (
            not isinstance(data, dict)
            or set(data) - {"action", "criteria", "clauses"}
            or data.get("action") != action
            or not isinstance(data.get("criteria"), dict)
        ):
            return {"status": "clarify"}
        fields = evidence(body, data.get("clauses", [body]))
        if (
            not fields
            or fields != data["criteria"]
            or "extensions" in fields
            or any(type(value) is int and value >= 2**53 for value in fields.values())
        ):
            return {"status": "clarify"}
        # Reject e.g. true or 1.0 where the evidence requires integer 1.
        Criteria(**data["criteria"])
        follow_up = action == "narrow" or (
            action == "select" and bool(ONLY.search(body))
        )
        return proposals.edit(action, fields, current, follow_up=follow_up)
    except (OptimizerError, ValueError, TypeError, RecursionError):
        return {"status": "clarify"}
