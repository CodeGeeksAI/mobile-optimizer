"""Propose filters, then compare the owner's actual selection with a space target."""

from __future__ import annotations

import re
from dataclasses import replace
from decimal import Decimal

from mobopt.assistant.network import Failure

GB = 1024**3
GOAL = re.compile(
    r"(?:(?:i want to|please|can you|vorrei|voglio|puoi) )?"
    r"(?:free(?: up)?|reclaim|recover|libera(?:re)?|recupera(?:re)?) "
    r"(?:at least |almeno )?(\d{1,7}(?:[.,]\d{1,3})?)\s*gb"
    r"(?: of space| di spazio)?(?: (.+))?"
)
PROTECTION = re.compile(
    r"(?:(?:without (?:touching|moving)|excluding) (?:my )?photos (?:or|and) videos (?:from|since)"
    r"|senza (?:toccare|spostare) (?:le )?foto (?:o|e|né) (?:i )?video (?:dal|a partire dal)) "
    r"((?:19|20)\d\d)(?: onward[s]?| and later| or later| in poi)?"
)


def propose(text, current, count):
    match = GOAL.fullmatch(text)
    if not match:
        return None
    target = round(Decimal(match[1].replace(",", ".")) * GB)
    if not 0 < target < 2**53:
        return {"status": "clarify"}
    proposal = {"action": "prepare", "operation": "move", "target_bytes": target}
    condition = match[2]
    # Do not silently drop extra requirements or replace existing restrictions.
    if condition:
        protected = PROTECTION.fullmatch(condition)
        if not protected:
            return {"status": "clarify"}
        ceiling = f"{int(protected[1]) - 1}-12-31"
        current = replace(current, date_to=min(current.date_to or ceiling, ceiling))
    if condition or not count:
        if current.category not in (None, "video"):
            return {"status": "clarify"}
        criteria = replace(
            current, category="video", min_bytes=max(current.min_bytes or 0, GB + 1)
        )
        proposal["criteria"] = criteria.report()
    return {"status": "proposed", "proposal": proposal}


def estimate(payload):
    target = payload["target_bytes"]
    selected = payload["selected_bytes"]
    mode = payload["operation"]
    if (
        type(target) is not int
        or not 0 < target < 2**53
        or type(selected) is not int
        or not 0 <= selected < 2**53
        or mode not in ("copy", "move")
    ):
        raise Failure("invalid")
    estimate = selected if mode == "move" else 0
    return {
        "status": "estimated",
        "target_bytes": target,
        "operation": mode,
        "estimated_bytes": estimate,
        "shortfall_bytes": max(0, target - estimate),
    }
