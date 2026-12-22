"""Ground every proposed file filter in the original, local question."""

from __future__ import annotations

import re

from mobopt.android.file_filters import Criteria
from mobopt.assistant import candidates, meaning, proposals, structured
from mobopt.errors import OptimizerError

ONLY = re.compile(r"\b(only|solo)\b")
filters = meaning.filters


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
        or not catalog.get("files", {}).get("available")
        or proposals.WITHIN_RESULTS.search(body)
    ):
        return None
    return action, body


def validate(request, fields, current, question, serial, *, reviewed=None):
    action, body = request
    decision = meaning.check(body, fields, action=action)
    if decision == "conflict":
        return {"status": "clarify", "reason": "unverified_meaning"}
    follow_up = action == "narrow" or (action == "select" and bool(ONLY.search(body)))
    result = proposals.edit(action, fields, current, follow_up=follow_up)
    if decision == "review" and result["status"] == "proposed":
        interpretation = meaning.review(serial, question, action, fields, current)
        if reviewed is None:
            return {
                "status": "clarify",
                "reason": "unverified_meaning",
                "interpretation": interpretation,
            }
        if reviewed == interpretation:
            return result
    if reviewed is not None:
        return {"status": "invalid"}
    return result


def reviewed(question, interpretation, current, serial, catalog):
    """A local button can accept a meaning, never a remote draft or approval."""
    route = request(question, current, catalog)
    if not route or not isinstance(interpretation, dict):
        return {"status": "invalid"}
    fields = interpretation.get("criteria")
    candidates.criteria(fields)
    return validate(route, fields, current, question, serial, reviewed=interpretation)


def validated_reply(request, reply, current, *, question="", serial=None):
    try:
        fields = structured.provider_fields(reply)
        return validate(request, fields, current, question, serial)
    except (OptimizerError, ValueError, TypeError, RecursionError):
        return {"status": "clarify", "failure": "malformed"}
