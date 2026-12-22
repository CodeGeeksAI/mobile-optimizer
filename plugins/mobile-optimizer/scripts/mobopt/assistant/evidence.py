"""Read-only host goals. Resolve the meaning before consulting any evidence."""

from mobopt import sessions
from mobopt.android import adb
from mobopt.android.file_dates import valid_day
from mobopt.assistant import (
    candidates,
    capabilities,
    history,
    investigation,
    maintenance,
    meaning,
    proposals,
)
from mobopt.assistant.budget import Budget
from mobopt.errors import OptimizerError

PARAMETERS = {
    "slowness": set(),
    "reclaim": {"target_bytes", "exclude_photos"},
    "history": {"source", "period"},
    "total": {"scope", "criteria"},
}


def history_bounds(source, period, question):
    """The host cannot choose a different time window or infer an earlier reading."""
    if source not in ("saved", "activity"):
        raise ValueError
    text = question.casefold()
    if isinstance(period, dict):
        if (
            set(period) != {"date_from", "date_to"}
            or not all(valid_day(day) for day in period.values())
            or period["date_from"] > period["date_to"]
        ):
            raise ValueError
        expected = period["date_from"], period["date_to"]
    elif period in ("yesterday", "today"):
        expected = history.period(period)
    elif period == ("latest" if source == "saved" else "all"):
        expected = None, None
    else:
        raise ValueError
    if history.route(text) != source or not history.supported(text):
        return None
    if history.period(text) == expected:
        return expected
    return None


def total(serial, filters, budget, question):
    budget.consult()
    device = adb.select_device(serial)
    budget.consult()
    data = candidates.measure(device, filters, references=False)
    data.update(method="files scan", criteria=filters.report())
    if capabilities.ITALIAN.search(question.casefold()):
        coverage = "parziale" if data["coverage"] == "partial" else "completa"
        answer = (
            f"Memoria condivisa · {data['count']} file, {data['bytes']} byte. "
            f"Scansione {coverage} del {data['measured_at']}. "
            f"Omissioni {data['gap_count']}. File incerti esclusi {data['uncertain']}."
        )
    else:
        answer = (
            f"Shared storage · {data['count']} matches, {data['bytes']} bytes. "
            f"Coverage {data['coverage']} at {data['measured_at']}. "
            f"Gaps {data['gap_count']}. Uncertain files excluded {data['uncertain']}."
        )
    return candidates.outcome(
        "answered", "ready", evidence=data, answer=answer, budget=budget.state()
    )


def host(args, payload):
    question, candidate = payload["question"], payload["candidate"]
    action = candidate["action"]
    if action in maintenance.INPUTS:
        return maintenance.host(args.serial, payload)
    if (
        "review" in payload
        or action not in PARAMETERS
        or candidate.keys() - {"action", "version", "kind"} != PARAMETERS[action]
    ):
        return candidates.invalid()
    conflict = candidates.outcome("clarify", "unverified_meaning")
    try:
        if action == "total":
            if candidate["scope"] != "library":
                return candidates.invalid()
            filters = candidates.criteria(candidate["criteria"])
            verb, body = proposals.verb(proposals.sentence(question))
            if (
                verb != "total"
                or meaning.check(body, candidate["criteria"], action="total")
                != "verified"
            ):
                return conflict
        elif action == "history":
            bounds = history_bounds(candidate["source"], candidate["period"], question)
            if not bounds:
                return conflict
        else:
            target = candidate.get("target_bytes")
            if action == "reclaim" and (
                type(target) is not int
                or not 0 < target < 2**53
                or candidate["exclude_photos"] is not True
            ):
                return candidates.invalid()
            if investigation.request(question) != (action, target):
                return conflict
    except (OptimizerError, TypeError, ValueError):
        return candidates.invalid()

    if not args.serial:
        return candidates.outcome("redirect", "device_unavailable")
    catalog = capabilities.catalog(connected=True, profile=True)
    tool = catalog.get(action, {})
    if (
        not tool.get("available")
        or tool.get("candidate", {}).get("version") != candidates.VERSION
        or not (PARAMETERS[action] - {"scope"}).issubset(tool.get("inputs", []))
        or (action == "total" and not catalog.get("files", {}).get("available"))
        or capabilities.guide(question, connected=True, profile=True)
    ):
        return candidates.outcome("redirect", "unsupported")
    budget = Budget()
    try:
        if action == "total":
            return total(args.serial, filters, budget, question)
        if action == "history":
            budget.consult()
            sessions.bind_phone(args.serial)
            data = history.read(
                args.serial, question, True, candidate["source"], *bounds
            ).data
            answer = data.pop("answer")
            data.pop("status")
            return candidates.outcome(
                "answered", "ready", evidence=data, answer=answer, budget=budget.state()
            )
        result = investigation.run(
            (action, target), question, args.serial, True, payload
        )
        status = result.pop("status")
        reason = "budget_limit" if status == "limit" else "ready"
        return candidates.outcome(status, reason, **result)
    except (OptimizerError, OSError):
        return candidates.outcome(
            "redirect", "device_unavailable", budget=budget.state()
        )
    except OverflowError:
        return candidates.outcome("clarify", "result_limit", budget=budget.state())
