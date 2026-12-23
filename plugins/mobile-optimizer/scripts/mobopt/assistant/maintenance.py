"""Read-only destinations. A host interpretation must match the whole question."""

import calendar
import re
from datetime import date, timedelta

from mobopt import diagnostic_history, sessions
from mobopt.assistant import capabilities, proposals, review_goals
from mobopt.render import human_size

INPUTS = {
    **review_goals.INPUTS,
    "apps": ["filter", "days", "months"],
    "cleanup": ["group"],
    "health": ["indicator"],
    "performance": [],
    "diagnostics": ["days", "date_from", "date_to", "metric"],
}

GROUPS = {
    "thumbnail-cache": r"thumbnails?|thumbnail caches?|(?:cache (?:delle )?)?miniature",
    "temp-files": r"temporary files|file temporanei",
    "gallery-bin": r"gallery (?:recycle )?bin|cestino (?:della )?galleria",
    "app-installers": r"app installer(?:s| files)|pacchetti di installazione",
    "whatsapp-sent": r"sent whatsapp media|whatsapp sent files|file inviati con whatsapp",
    "app-caches": r"app caches?|cache (?:delle )?app",
    "empty-folders": r"empty folders|cartelle vuote",
}
INDICATORS = {
    "temperature_c": r"(?:battery )?temperature|temperatura(?: (?:della )?batteria)?",
    "battery_condition": r"battery(?: health| condition)?|(?:stato (?:della )?)?batteria",
    "charge_percent": r"battery (?:level|charge)|carica (?:della )?batteria",
    "available_ram_bytes": r"(?:available )?ram|ram disponibile",
    "uptime_days": r"uptime|giorni dall'ultimo riavvio",
    "patch_age_days": r"android patch|patch android",
}
TOPIC = re.compile(
    r"\b(?:apps?|applications?|applicazioni|process(?:es|i|o)?|packages?|pacchetto|"
    r"cleanup|pulizia|cache|prestazioni|performance|health|salute|diagnostic\w*|"
    r"miniature|thumbnails?|that group|quel gruppo|questo gruppo)\b"
)
UNUSED = re.compile(
    r"(?:(?:which |what )?apps (?:i (?:haven't|have not)|(?:haven't|have not) i) used|"
    r"unused apps|(?:quali )?(?:app|applicazioni) (?:che )?(?:non uso|non ho usato|inutilizzate))"
    r"(?: (?:in|for|da) (?:the last |almeno |at least )?(\w+) (days?|giorn[oi]|months?|mes[ei]))?"
)
HISTORY = (
    r"(?:diagnostic history|saved diagnostics|saved readings|"
    r"storico (?:della )?diagnostica|cronologia diagnostica|diagnostica salvata|letture salvate)"
)


METRICS = {
    "temperature_c": ("Battery temperature", "Temperatura batteria", " °C"),
    "cpu_percent": ("CPU", "CPU", "%"),
    "available_ram_bytes": ("Available RAM", "RAM disponibile", ""),
}


def dated_reading(text):
    match = re.fullmatch(
        r"(?:what was |qual era |com'era )?(?:the |my |la |l')?"
        r"(battery temperature|temperatura(?: della batteria)?|cpu(?: usage)?|uso cpu|available ram|ram disponibile)"
        r" (?:on |il )?(yesterday|ieri|\d{4}-\d{2}-\d{2})",
        text,
    )
    if not match:
        return None
    metric = (
        "cpu_percent"
        if "cpu" in match[1]
        else "available_ram_bytes"
        if "ram" in match[1]
        else "temperature_c"
    )
    try:
        day = (
            date.today() - timedelta(days=1)
            if match[2] in ("yesterday", "ieri")
            else date.fromisoformat(match[2])
        )
    except ValueError:
        return None
    return dict(
        action="diagnostics",
        metric=metric,
        date_from=day.isoformat(),
        date_to=day.isoformat(),
    )


def answer(serial, proposal, it):
    metric = proposal["metric"]
    sessions.bind_phone(serial)
    rows = diagnostic_history.history(
        serial, date_from=proposal["date_from"], date_to=proposal["date_to"]
    ).data["samples"]
    en, italian, unit = METRICS[metric]
    label = italian if it else en
    for sample in reversed(rows):
        if (value := sample.get(metric)) is not None:
            measured = "Ultima lettura salvata" if it else "Last saved reading"
            display = f"{value}{unit}" if unit else human_size(value)
            return f"{measured} · {sample['measured_at']} · {label} {display}"
    missing = "Nessuna lettura salvata" if it else "No saved reading"
    return f"{missing} · {proposal['date_from']} · {label}"


def request(question, *, workspace=True):
    text = " ".join(question.casefold().replace("’", "'").split()).strip(" ?!.")
    if goal := review_goals.request(question, text, workspace=workspace):
        return goal
    text = re.sub(
        r"^(?:please |per favore )?(?:show(?: me)?|open|list|check|what is|what's|"
        r"mostra(?:mi)?|apri|elenca|controlla|qual è) ",
        "",
        text,
    )
    text = re.sub(r"^(?:the|my|le|lo|i|la|il) ", "", text)
    if reading := dated_reading(text):
        return reading
    if text in (
        "apps",
        "applications",
        "app",
        "applicazioni",
        "all apps",
        "tutte le app",
    ):
        return dict(action="apps", filter="all")
    if text in ("preinstalled apps", "app preinstallate", "applicazioni preinstallate"):
        return dict(action="apps", filter="preinstalled")
    if match := UNUSED.fullmatch(text):
        count, unit = match.groups()
        if not count:
            return dict(action="apps", filter="unused", days=60)
        amount = (
            int(count)
            if re.fullmatch(r"[1-9][0-9]{0,3}", count)
            else 1
            if count == "un"
            else proposals.COUNTS.get(count)
        )
        if amount:
            field = "months" if unit.startswith("m") else "days"
            return {"action": "apps", "filter": "unused", field: amount}
    if text in ("cleanup", "pulizia", "cleanup groups", "gruppi di pulizia"):
        return dict(action="cleanup")
    for group, pattern in GROUPS.items():
        if re.fullmatch(
            rf"(?:(?:cleanup(?: group)?|pulizia|gruppo(?: di pulizia)?) )?(?:{pattern})(?: cleanup group)?",
            text,
        ):
            return dict(action="cleanup", group=group)
    if text in (
        "health",
        "phone health",
        "salute",
        "salute del telefono",
        "diagnostica",
        "diagnostics",
    ):
        return dict(action="health")
    for indicator, pattern in INDICATORS.items():
        if re.fullmatch(rf"(?:{pattern})(?: now| adesso| ora)?", text):
            return dict(action="health", indicator=indicator)
    if text in (
        "performance",
        "phone performance",
        "prestazioni",
        "prestazioni del telefono",
        "cpu",
        "cpu usage",
        "uso cpu",
        "processes",
        "processi",
    ):
        return dict(action="performance")
    if match := re.fullmatch(
        HISTORY
        + r"(?: (?:(?:for )?(?:the )?last|(?:degli |negli )?ultimi) (7|30|90) (?:days|giorni))?",
        text,
    ):
        return dict(action="diagnostics", days=int(match[1] or "30"))
    if match := re.fullmatch(
        HISTORY
        + r" (?:(?:from|dal) )?(\d{4}-\d{2}-\d{2})(?: (?:to|al) (\d{4}-\d{2}-\d{2}))?",
        text,
    ):
        try:
            start = date.fromisoformat(match[1])
            end = date.fromisoformat(match[2] or match[1])
        except ValueError:
            return None
        if start <= end:
            return dict(
                action="diagnostics",
                date_from=start.isoformat(),
                date_to=end.isoformat(),
            )
    if re.fullmatch(HISTORY + r" (?:yesterday|ieri)", text):
        day = (date.today() - timedelta(days=1)).isoformat()
        return dict(action="diagnostics", date_from=day, date_to=day)


def age_days(months, today):
    year, month = divmod(today.year * 12 + today.month - 1 - months, 12)
    day = min(today.day, calendar.monthrange(year, month + 1)[1])
    return (today - date(year, month + 1, day)).days


def resolve(
    question, serial, connected, candidate=None, *, workspace=True, payload=None
):
    """Match before falling through to file handling or optional disclosure."""
    proposal = request(question, workspace=workspace)
    text = question.casefold()
    it = bool(capabilities.ITALIAN.search(text))
    if candidate is not None:
        from mobopt.assistant import candidates

        fields = {k: v for k, v in candidate.items() if k not in {"version", "kind"}}
        types = {
            "days": int,
            "months": int,
            "target_bytes": int,
            "exclude_photos": bool,
        }
        if fields.keys() - {"action", *INPUTS[candidate["action"]]} or any(
            type(value) is not types.get(key, str) for key, value in fields.items()
        ):
            return candidates.invalid()
        if fields != proposal:
            return candidates.outcome("clarify", "unverified_meaning")
    if not proposal:
        if capabilities.HELP.fullmatch(text.strip(" ?!.")):
            return None
        if message := review_goals.clarification(text.strip(" ?!."), it):
            return dict(status="clarify", reason="ambiguous", answer=message)
        if not TOPIC.search(text):
            return None
        # Explicit file-name filters and installer searches still belong to Files.
        if proposals.literal(text.rstrip(" ?!."))[1] or re.search(
            r"\b(?:app installers?|whats app)\b", text
        ):
            return None
        return dict(
            status="clarify",
            reason="ambiguous",
            answer=(
                "Specifica la vista e i filtri. Prova «App inutilizzate da 60 giorni» o «Apri le miniature»."
                if it
                else "Specify the view and filters. Try “Unused apps for 60 days” or “Open thumbnails”."
            ),
        )
    action = proposal["action"]
    tool = capabilities.catalog(connected=connected, profile=bool(serial)).get(
        action, {}
    )
    if not serial or (not connected and action != "diagnostics"):
        return capabilities.unavailable(question)
    if (
        not tool.get("available")
        or not (proposal.keys() - {"action"}).issubset(tool.get("inputs", []))
        or (candidate and tool.get("candidate", {}).get("version") != 1)
    ):
        return dict(
            status="redirect",
            reason="unsupported",
            answer="Vista non disponibile." if it else "This view is unavailable.",
        )
    if "target" in proposal or action == "restore-animations":
        return review_goals.resolve_target(proposal, serial, it, payload or {})
    if "months" in proposal:
        proposal["days"] = age_days(proposal.pop("months"), date.today())
    result = dict(status="proposed", proposal=proposal)
    if "metric" in proposal:
        result["answer"] = answer(serial, proposal, it)
        del proposal["metric"]
    return result


def host(serial, payload):
    from mobopt.assistant import candidates

    if "review" in payload:
        return candidates.invalid()
    result = resolve(payload["question"], serial, True, payload["candidate"])
    reason = result.pop("reason", "ready")
    return candidates.outcome(reason=reason, **result)
