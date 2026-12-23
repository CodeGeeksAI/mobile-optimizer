"""Ground proposed filters in the original turn, without model-authored text."""

from __future__ import annotations

import re

from mobopt import sessions, transfer_plan
from mobopt.android.file_filters import Criteria
from mobopt.assistant import clarifications, proposals

# Evidence for a field can occur anywhere in the request. Consume spans, not
# model-supplied quotes or clauses. Keep all unaccounted terms for review.
SIZE_ORDER = re.compile(
    r"\b(?:bulkiest|heaviest|largest by size|pi[uù] voluminos[ie]|"
    r"(?:che )?(?:mi |ci )?(?:rubano|mangiano|consumano|usano) pi[uù] (?:spazio|memoria)|"
    r"(?:that )?(?:consume|eat up|use up) the most (?:space|storage)|"
    r"(?:sorted|ordered|ranked) by size(?: descending)?|"
    r"ordinat[ie] per dimensione(?: decrescente)?)\b"
)
DATE_ORDER = re.compile(
    r"\b(?:(?:sorted|ordered|ranked) by date(?: descending)?|"
    r"ordinat[ie] per data(?: decrescente)?)\b"
)
# Unknown prose can be reviewed. A conflicting operation, reference,
# exclusion, bound, date direction or unsupported order cannot be waived.
CONFLICT = re.compile(
    r"\b(?:no|not|non|never|mai|senza|without|tranne|except|esclud\w*|exclud\w*|"
    r"skip|avoid|ignora|ignore|don['’]?t|or|oppure|o|"
    r"before|after|until|since|prima|dopo|fino|precedenti|successivi|"
    r"oldest|smallest|ascending|ascendente|crescent[ei]|vecchi[ei]|piccol[ei]|"
    r"selected|marked|visible|results|these|those|them|selection|"
    r"visibili|risultati|selezion\w*|quest[ie]|quell[ie]|"
    r"delete|remove|copy|move|transfer|send|select|mark|add|upload|share|approve|confirm|"
    r"cancell\w*|elimin\w*|copi\w*|spost\w*|trasfer\w*|aggiungi\w*|conferm\w*|"
    r"nome|name|named|filename|chiamat\w*|whatsapp|telegram|downloads|camera|"
    r"yesterday|today|ieri|oggi|summer|estate|[kmgt]i?b|bytes?)\b|[<>≤≥/\\\"“«]"
)


def inspect(body, issue=None):
    """Return each grounded field plus the words a person must still check."""
    text = proposals.search_scope(body.casefold()).replace("’", "'")
    text = re.sub(r"\b(?:i(?:'d| would) like to see|let me see|can i see) ", "", text)
    text = re.sub(r",(?=\s)", "", text)
    text = DATE_ORDER.sub("latest", SIZE_ORDER.sub("largest", text))
    text = re.sub(r"\bfirst\b", "top", text)
    fields = {}
    if bounded := clarifications.bounds(text):
        text, fields, corrected = bounded
        if corrected:
            return None
    unknown = []
    if (
        proposals.filter_terms(
            text, fields, issue if issue is not None else {}, unknown
        )
        is None
    ):
        return None
    if CONFLICT.search(" ".join(unknown)):
        return None
    return fields, unknown


def filters(body):
    """Only fully supported readings may become saved meanings."""
    evidence = inspect(body)
    if evidence and not evidence[1]:
        return evidence[0]
    return None


def check(body, suggested, *, action="show"):
    """Compare every explicit constraint, including any omitted by the model."""
    evidence = inspect(body)
    if not evidence or not suggested:
        return "conflict"
    fields, unknown = evidence
    # A number with an unfamiliar order word can support a question about
    # that order. Never let a model pick the count or invent a source/date.
    counts = [word for word in unknown if proposals.LIMIT.fullmatch(word)]
    if counts:
        if len(counts) != 1 or fields.keys() & {"latest", "largest"}:
            return "conflict"
        number = counts[0]
        unknown.remove(number)
        key = "latest" if "latest" in suggested else "largest"
        fields[key] = int(number) if number.isdigit() else proposals.COUNTS[number]
    if any(re.search(r"\d", word) for word in unknown):
        return "conflict"
    # A new word for a file type may be offered for explicit review on a
    # library search. It cannot change a known category or inform a selection.
    if (
        action == "show"
        and len(unknown) == 1
        and re.fullmatch(r"[^\W\d_]+", unknown[0])
        and proposals.FILE_TOPIC.search(body)
        and not fields.keys() & {"category", "extensions"}
        and "category" in suggested
    ):
        fields["category"] = suggested["category"]
    if not fields:
        return "conflict"
    expected, actual = Criteria(**fields), Criteria(**suggested)
    for key in fields.keys() | suggested.keys():
        original, candidate = getattr(expected, key), getattr(actual, key)
        if key == "extensions":
            original, candidate = set(original), set(candidate)
        if original != candidate:
            return "conflict"
    return "review" if unknown or counts else "verified"


def review(serial, question, action, fields, current):
    """Bind the proposed reading to this local question and phone, never to an operation."""
    interpretation = {"action": action, "criteria": fields}
    digest = transfer_plan.fingerprint(
        {
            "phone": serial,
            "session": sessions.current(),
            "question": question,
            "interpretation": interpretation,
            "current": current.report(),
        }
    )
    return {**interpretation, "review": digest}
