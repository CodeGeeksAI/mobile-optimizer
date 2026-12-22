"""Read-only answers from local measurements and activity, without a model."""

import re
from datetime import date, datetime, timedelta

from mobopt import activity, storage_history
from mobopt.android.file_dates import check_dates
from mobopt.assistant import capabilities, investigation, maintenance, proposals
from mobopt.errors import OptimizerError
from mobopt.render import Report, human_size


def period(text):
    dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text)
    yesterday = re.search(r"\b(yesterday|ieri)\b", text)
    today = re.search(r"\b(today|oggi)\b", text)
    if len(dates) > 2 or (dates and (yesterday or today)) or (yesterday and today):
        raise OptimizerError("provide one day or a date range in YYYY-MM-DD format")
    if dates:
        check_dates(dates[0], dates[-1], "auto")
        return dates[0], dates[-1]
    if yesterday or today:
        day = date.today()
        start = day - timedelta(days=1) if yesterday else day
        return start.isoformat(), day.isoformat() if today else start.isoformat()
    return None, None


def ask(serial, question, connected):
    if connected and proposals.literal(question.strip().rstrip("?!. "))[1]:
        return Report("Local question", data={"status": "unhandled"})
    if result := maintenance.resolve(question, serial, connected):
        if result["status"] == "proposed":
            result["status"] = "maintenance"
            notes = [
                result.get("answer", "Open this local view using the active profile.")
            ]
        else:
            if result["status"] == "clarify":
                result["status"] = "redirect"
            notes = [result["answer"]]
        return Report("Phone assistant", notes=notes, data=result)
    guidance = capabilities.guide(question, connected=connected, profile=bool(serial))
    if guidance:
        return Report("Phone assistant", notes=[guidance["answer"]], data=guidance)
    if investigation.request(question):
        if not connected:
            guidance = capabilities.unavailable(question)
            return Report("Phone assistant", notes=[guidance["answer"]], data=guidance)
        return Report(
            "Phone assistant",
            notes=["Use assistant propose to check the connected phone."],
            data={"status": "unhandled", "investigating": True},
        )
    saved = recorded(serial, question, connected)
    if saved:
        return saved
    if not connected:
        guidance = capabilities.unavailable(question)
        return Report("Phone assistant", notes=[guidance["answer"]], data=guidance)
    return Report(
        "Local question",
        notes=["Use the current phone and file selection."],
        data={"status": "unhandled"},
    )


def route(question):
    """Choose the evidence before parsing dates. File dates are filters."""
    if proposals.literal(question.strip().rstrip("?!. "))[1]:
        return "files"
    text = question.casefold()
    if re.search(
        r"\b(activity|operations?|changes?|changed|happened|did i do|freed|deleted|copied|moved|"
        r"attività|operazioni|cambiato|successo|fatto|liberato|eliminato|copiato|spostato)\b",
        text,
    ):
        return "activity"
    if (
        proposals.FILE_TOPIC.search(text)
        or proposals.verb(proposals.sentence(question))[0] == "total"
    ):
        return "files"
    if not re.search(
        r"\b(space|storage|capacity|free space|report|measurement|spazio|memoria|capacità|misura)\b",
        text,
    ):
        return "files"
    if re.search(
        r"\b(saved|yesterday|had|was|did|ieri|avevo|salvat[oa]|era|"
        r"last (?:measurement|report)|ultim[oa] (?:misura|report)|\d{4}-\d{2}-\d{2})\b",
        text,
    ):
        return "saved"
    return "current"


def supported(text):
    """Reject filters the installed day/range summaries cannot express."""
    without_dates = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", text)
    return not re.search(
        r"\b(?:week|month|year|settimana|mese|anno|"
        r"before|after|since|prima|dopo|not|non|except|tranne|only|solo|"
        r"run|execute|esegui|delete|move|copy|cancella|elimina|sposta|copia)\b|\d",
        without_dates,
    )


def recorded(serial, question, connected, *, explicit=False):
    """Both local conversation lookup and direct proposals use this decision."""
    source = route(question)
    if source == "files" or (
        source == "current" and (connected or explicit or not serial)
    ):
        return None
    if not serial:
        guidance = capabilities.unavailable(question)
        return Report("Phone assistant", notes=[guidance["answer"]], data=guidance)
    catalog = capabilities.catalog(connected=connected, profile=True)
    if not catalog.get("history", {}).get("available") or (
        source != "current" and not supported(question.casefold())
    ):
        answer = (
            "Controlla la cronologia locale del telefono. Usa date nel formato AAAA-MM-GG."
            if capabilities.ITALIAN.search(question.casefold())
            else "Check this phone’s local history. Use dates in YYYY-MM-DD format."
        )
        return Report(
            "Phone assistant",
            notes=[answer],
            data=dict(status="redirect", reason="unsupported", answer=answer),
        )
    if source == "current":
        source = "saved"  # Disconnected profile, only the saved reading is available.
    return read(serial, question, connected, source, *period(question.casefold()))


def read(serial, question, connected, source, start, end):
    """Only summary fields leave the journal or saved measurement store."""
    text = question.casefold()
    it = bool(
        re.search(
            r"\b(ieri|oggi|cosa|quanto|quanta|quanti|quali|attività|operazioni|spazio|memoria|liberato|ultima|ultimo|ho|avevo)\b",
            text,
        )
    )
    scope = start if start == end else f"{start} – {end}"
    if source == "activity":
        data = activity.report(serial, start, end, summary_only=True).data
        stats = data["summary"]
        period_label = scope or ("Tutte le date" if it else "All dates")
        if not stats["records"]:
            message = (
                "Nessuna attività registrata per questo telefono."
                if it
                else "No activity recorded for this phone."
            )
            answer = f"{period_label} · {message}"
        else:
            labels = (
                ("Voci", "completate", "parziali", "fallite", "esito ignoto")
                if it
                else ("Records", "completed", "partial", "failed", "unknown")
            )
            counts = " · ".join(
                f"{label} {stats[field]}"
                for label, field in zip(
                    labels, ("records", "complete", "partial", "failed", "unknown")
                )
            )
            answer = period_label + " · " + counts
            value = stats["measured_change_bytes"]
            label = (
                "Variazione misurata dello spazio libero"
                if it
                else "Measured free space change"
            )
            amount = (
                human_size(value)
                if value is not None
                else ("non disponibile" if it else "unavailable")
            )
            answer += f". {label}: {amount} ({stats['measured_change_bytes_records']}/{stats['records']})."
    else:
        snapshot = storage_history.latest(serial, start, end).data["report"]
        data = dict(date_from=start, date_to=end)
        if snapshot is None:
            answer = "Nessuna misura salvata." if it else "No saved measurement."
        else:
            measured = snapshot.get("measured_at")
            free = snapshot.get("free_bytes")
            try:
                stamp = datetime.fromisoformat(measured)
                if (
                    stamp.tzinfo is None
                    or type(free) is not int
                    or not 0 <= free < 2**53
                ):
                    raise ValueError
            except (TypeError, ValueError) as exc:
                raise OptimizerError(
                    "invalid saved measurement; scan storage again"
                ) from exc
            data.update(measured_at=measured, free_bytes=free)
            label = "Spazio libero misurato" if it else "Measured free space"
            answer = f"{label} ({measured}): {human_size(free)}."
        if scope:
            answer = f"{scope} · {answer}"
        if not connected:
            answer += (
                " Ricollega il telefono per una misura aggiornata."
                if it
                else " Reconnect this phone for a current measurement."
            )
    return Report(
        "Saved results",
        notes=[answer],
        data={**data, "status": "answered", "answer": answer, "source": source},
    )
