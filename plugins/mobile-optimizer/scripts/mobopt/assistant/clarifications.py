"""Local questions. Choices are text replies, never permissions."""

from __future__ import annotations

import re
from math import ceil, floor
from datetime import date

from mobopt.assistant import capabilities, formats

TRANSFER = re.compile(
    r"(?:(?:mi )?porti|porta(?:mi|re|rmi)?|trasferisci(?:mi)?|trasferire|"
    r"bring(?: me)?|transfer|send(?: me)?|put) (.+)",
    re.I,
)
AMBIGUOUS = re.compile(r"(?:prendi(?:mi)?|get(?: me)?|grab(?: me)?|fetch) (.+)", re.I)
VERBS = {
    "show": r"show(?: me| them)?|display|mostra(?:li|le|meli|mele|mi)?|fammi vedere",
    "select": r"select(?: them)?|mark(?: them)?|seleziona(?:li|le|meli|mele|mi)?|segna(?:li|le)?",
    "copy": r"(?:prepare (?:a )?)?copy(?: them)?|(?:prepara (?:una |la )?)?copia(?:li|le)?",
}
SETS = {
    "visible": r"visible(?: files| results)?|results|matches|visibili|risultati|file visibili",
    "marked": r"(?:marked|selected)(?: files)?|selection|selezione|(?:file )?(?:selezionat[ie]|contrassegnat[ie])",
}
REFERENCE = re.compile(
    r"(?:these|those|them|quest[ie]|quell[ie])(?: files?| risultati)?", re.I
)


def italian(question):
    text = question.casefold()
    return bool(capabilities.ITALIAN.search(text))


def ask(answer, *labels, status="clarify"):
    return {
        "status": status,
        "answer": answer,
        "choices": [{"label": label, "reply": label} for label in labels],
    }


def clean(text):
    return " ".join(text.casefold().split()).rstrip("?!.")


def missing_value(question, missing):
    it = italian(question)
    if missing == "year":
        year = date.today().year
        result = ask(
            "Di quale anno?" if it else "Which year?",
            *(str(year - offset) for offset in range(3)),
        )
    else:
        result = ask(
            "Quanti file vuoi includere?" if it else "How many files should I include?",
            "5",
            "10",
            "20",
        )
    return dict(result, reason="incomplete", missing=missing)


def choose_transfer(question, reply):
    it = italian(question)
    if reply:
        text = clean(reply)
        if re.fullmatch(VERBS["copy"], text):
            return "Copia" if it else "Copy"
        if re.fullmatch(r"(?:prepare (?:a )?)?move(?: them)?|sposta(?:li|le)?", text):
            return "Sposta" if it else "Move"
        return None
    if it:
        result = ask("Vuoi copiare o spostare i file?", "Copia", "Sposta")
    else:
        result = ask("Copy or move the files?", "Copy", "Move")
    return dict(result, reason="ambiguous", missing="action")


def choose_verb(question, reply):
    if reply:
        for verb, pattern in VERBS.items():
            if re.fullmatch(pattern, clean(reply)):
                return verb
        return None
    if italian(question):
        return ask(
            "Cosa vuoi fare con questi file?",
            "Mostra",
            "Seleziona",
            "Prepara una copia",
        )
    return ask(
        "What would you like to do with these files?",
        "Show",
        "Select",
        "Prepare a copy",
    )


def named_scope(text, *, visible_count, selection_count):
    for name, pattern in SETS.items():
        count = visible_count if name == "visible" else selection_count
        if re.fullmatch(
            rf"(?:(?:only|solo|use|usa) )?(?:(?:the|those|i|le|la|quelli|quelle) )?"
            rf"(?:{count} )?(?:{pattern})(?: \({count}\))?",
            clean(text),
        ):
            return name
    return None


def scope(question, *, visible_count, selection_count, same_set, reply=None):
    """Equal counts alone never establish that the two sets are identical."""
    if reply:
        return named_scope(
            reply, visible_count=visible_count, selection_count=selection_count
        )
    if (
        visible_count
        and selection_count
        and not (same_set is True and visible_count == selection_count)
    ):
        if italian(question):
            return ask(
                "Quali file vuoi usare?",
                f"Visibili ({visible_count})",
                f"Selezionati ({selection_count})",
            )
        return ask(
            "Which files should I use?",
            f"Visible ({visible_count})",
            f"Selected ({selection_count})",
        )
    if selection_count:
        return "marked"
    if visible_count:
        return "visible"
    return {"status": "clarify"}


# Only translate an explicit, single subject into a proposed filename filter.
# A more complex condition needs a new request, never a partial translation.
SUBJECT = re.compile(
    r"((?:.*? )?(?:videos?|photos?|images?|pictures?|foto|immagini)(?: .*?)?) "
    r"(?:showing|depicting|featuring|of|with|del|della|di|che mostrano|in cui si vede|con|che ritraggono) "
    r"(?:(?:the|my|un|una|il|lo|la|i|le) )?([^\W\d_]+)( .*)?",
    re.I,
)


def content(question, name, reply):
    it = italian(question)
    label = f"Cerca “{name}” nel nome" if it else f"Find “{name}” in the name"
    if reply:
        return clean(reply) in {
            clean(label),
            "nel nome",
            "nome file",
            "in the name",
            "filename",
        }
    answer = (
        "Non posso riconoscere il contenuto. Vuoi cercare nel nome del file? Nessun contenuto è stato condiviso."
        if it
        else "I can’t recognize content. Search the file name instead? No media was shared."
    )
    return ask(answer, label, status="content")


DATE_RANGE = re.compile(
    r"\b(dal?|from|tra|fra|between) ((?:19|20)\d\d(?:-\d\d-\d\d)?) "
    r"(al?|to|through|e|and) ((?:19|20)\d\d(?:-\d\d-\d\d)?)\b"
)
SIZE_RANGE = re.compile(
    rf"\b(tra|fra|between|da|from) ({formats.VALUE}) *({formats.UNIT})? "
    rf"(e|and|to|a) ({formats.VALUE}) *({formats.UNIT})\b"
)


def bounds(text):
    """Return the unconsumed words, valid bounds and any proposed correction."""
    low = text.casefold()
    if match := SIZE_RANGE.search(low):
        start, a, unit, join, b, second_unit = match.groups()
        if (start in {"tra", "fra", "between"}) != (join in {"e", "and"}):
            return None
        first = formats.amount(a, unit or second_unit)
        second = formats.amount(b, second_unit)
        lower, upper = sorted((first, second))
        corrected = None
        if first > second:
            corrected = f"{formats.size_label(b, second_unit)} – {formats.size_label(a, unit or second_unit)}"
        fields = {"min_bytes": ceil(lower), "max_bytes": floor(upper)}
    elif match := DATE_RANGE.search(low):
        start, a, join, b = match.groups()
        if (start in {"tra", "fra", "between"}) != (join in {"e", "and"}):
            return None
        if len(a) != len(b):
            return None
        first, last = sorted((a, b))
        if len(first) == 4:
            first, last = first + "-01-01", last + "-12-31"
        try:
            date.fromisoformat(first)
            date.fromisoformat(last)
        except ValueError:
            return None
        corrected = f"{b} – {a}" if a > b else None
        fields = {"date_from": first, "date_to": last}
    else:
        matches = list(formats.BOUND.finditer(low))
        if len(matches) != 2:
            return None
        left, right = matches
        if low[left.end() : right.start()].strip() not in {"", "e", "and", ","}:
            return None
        a, b = formats.bound(left), formats.bound(right)
        if a.key == b.key:
            return None
        minimum, maximum = (a, b) if a.key == "min_bytes" else (b, a)
        lower, upper = minimum.threshold(), maximum.threshold()
        corrected = None
        if lower > upper:
            lower = minimum.threshold(maximum.value)
            upper = maximum.threshold(minimum.value)
            if lower > upper:
                return None
            left_sign = ">" if minimum.offset else "≥"
            right_sign = "<" if maximum.offset else "≤"
            corrected = f"{left_sign} {maximum.label}, {right_sign} {minimum.label}"
        fields = {"min_bytes": lower, "max_bytes": upper}
        return low[: left.start()] + low[right.end() :], fields, corrected
    return low[: match.start()] + low[match.end() :], fields, corrected


def correction(question, corrected, reply):
    if reply:
        return clean(reply) in {
            "usa intervallo",
            "use range",
            "sì",
            "si",
            "yes",
            "ok",
            clean(corrected),
        }
    if italian(question):
        return ask(
            f"I limiti sono invertiti. Vuoi usare {corrected}?", "Usa intervallo"
        )
    return ask(f"The bounds are reversed. Use {corrected}?", "Use range")
