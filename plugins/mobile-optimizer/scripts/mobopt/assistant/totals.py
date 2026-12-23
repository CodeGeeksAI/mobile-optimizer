"""Resolve a numeric follow-up against existing snapshots without changing them."""

from __future__ import annotations

import re

from mobopt.assistant import clarifications

TOTAL = re.compile(
    r"(?:(?:e |and )?(?:quanto (?:spazio )?(?:pesa(?:no)?|occupa(?:no)?)|"
    r"quanti (?:[kmgt]i?b|byte|gigabyte) (?:occupa(?:no)?|pesa(?:no)?)|"
    r"quant[ie](?: sono| file| byte)?|dimensione totale|peso totale|totale|"
    r"how many (?:[kmgt]i?b|gigabytes|bytes) (?:do|does|will)|"
    r"how many(?: files| bytes)?(?: are there| are they)?|"
    r"how (?:big|large) (?:are|is)|"
    r"how much (?:space|storage) (?:do|does|will(?= .+ (?:take up|use|occupy)\b))|"
    r"what(?:'s| is) (?:the |their )?(?:total )?size(?: of)?|total size|total))"
    r"(?: in totale?)?(?: (.+?))?(?: take up| use| occupy| are there| do i have| ci sono| ho)?"
    r"(?: in totale?| altogether)?(?: sul (?:mio )?telefono| on (?:my |the )?phone)?",
    re.I,
)


def resolve(text, *, visible_count, count, same_set, reply=None):
    match = TOTAL.fullmatch(clarifications.clean(text))
    if not match:
        return None
    target = match[1] or ""
    requested = clarifications.named_scope(
        target, visible_count=visible_count, selection_count=count
    )
    if requested:
        if reply:
            return None
        scope = requested
    elif target in {"", "they", "it", "in total", "in totale", "altogether"} or (
        clarifications.REFERENCE.fullmatch(target)
    ):
        if visible_count == 0 and not count:
            scope = "visible" if not reply else None
        else:
            scope = clarifications.scope(
                text,
                visible_count=visible_count,
                selection_count=count,
                same_set=same_set,
                reply=reply,
            )
        if not isinstance(scope, str):
            return scope
    else:
        return None
    return {"status": "proposed", "proposal": {"action": "measure", "scope": scope}}
