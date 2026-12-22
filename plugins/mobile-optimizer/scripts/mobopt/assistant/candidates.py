"""Version 1 suggestions. Only the local entry point may measure a result."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from mobopt import destinations
from mobopt.android import adb, browser
from mobopt.android.file_filters import Criteria
from mobopt.assistant import capabilities, meaning, proposals, views
from mobopt.assistant.budget import Budget
from mobopt.errors import OptimizerError

VERSION = 1
MAX_REQUEST = 16_384
RECOVERY = {
    "invalid_candidate": "Check the candidate format in the host guide.",
    "device_unavailable": "Check the phone connection and retry with doctor.",
    "unsupported": "Check installed capabilities with assistant propose and a help question.",
    "unverified_meaning": "Check the operation, file type and filters with the owner.",
    "result_limit": "Specify a narrower range or a smaller result limit.",
}
FILTERS = {
    "source",
    "category",
    "extensions",
    "min_bytes",
    "max_bytes",
    "date_from",
    "date_to",
    "date_basis",
    "exclude_month",
    "exclude_year",
    "largest",
    "latest",
}


def unique_keys(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key")
    return result


def decode(raw):
    if len(raw) > MAX_REQUEST:
        raise ValueError("oversized request")
    data = json.loads(raw, object_pairs_hook=unique_keys)
    if not isinstance(data, dict):
        raise ValueError("expected an object")
    return data


def criteria(fields):
    """No expressions, paths, private literals, media override or null defaults."""
    if (
        not isinstance(fields, dict)
        or not fields
        or fields.keys() - FILTERS
        or None in fields.values()
    ):
        raise ValueError("invalid criteria")
    checked = Criteria(**fields)
    if (
        any(
            value is not None and value >= 2**53
            for value in (checked.min_bytes, checked.max_bytes)
        )
        or ("extensions" in fields and not 1 <= len(fields["extensions"]) <= 32)
        or (
            "date_basis" in fields
            and not fields.keys()
            & {"date_from", "date_to", "latest", "exclude_month", "exclude_year"}
        )
    ):
        raise ValueError("invalid filter combination")
    return checked


def outcome(status, reason, **data):
    # This engine never observes the host's billing or model usage.
    return dict(version=VERSION, status=status, reason=reason, host_usage=None, **data)


def invalid():
    return outcome("invalid", "invalid_candidate")


def measure(device, filters, *, references=True):
    files = []

    def collect(batch):
        if not references:
            return  # Stream a total without retaining a result set.
        # Keep inert versions only. A path, filename or metadata string may
        # contain instructions and cannot be used to bind a later operation.
        if len(files) + len(batch["files"]) > views.MAX_FILES:
            raise OverflowError
        for item in batch["files"]:
            if max(item["size"], item["modified"]) >= 2**53:
                raise OverflowError
            files.append({key: item[key] for key in ("id", "size", "modified")})

    data = browser.scan(device, emit=collect, criteria=filters).data
    if data["bytes"] >= 2**53:
        raise OverflowError
    result = dict(
        serial=device.serial,
        measured_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        coverage=data["status"],
        gap_count=len(data["gaps"]),
        count=data["count"],
        bytes=data["bytes"],
        uncertain=data["uncertain_count"],
    )
    if references:
        result["files"] = files
    return result


def host(args, payload):
    """An explicit candidate is terminal. Do not retry on a provider or local guess."""
    if (
        args.step != "propose"
        or args.provider
        or args.billing
        or args.confirm
        or set(payload) - {"review"} != {"question", "candidate"}
    ):
        return invalid()
    question, candidate = payload["question"], payload["candidate"]
    if (
        not isinstance(question, str)
        or not question.strip()
        or len(question) > 1600
        or not question.isprintable()
        or not isinstance(candidate, dict)
        or type(candidate.get("version")) is not int
        or candidate["version"] != VERSION
        or candidate.get("kind") != "request"
        or not isinstance(candidate.get("action"), str)
    ):
        return invalid()
    if candidate["action"] not in {"show", "prepare"}:
        from mobopt.assistant import evidence

        return evidence.host(args, payload)
    return file_request(args, payload)


def file_request(args, payload):
    question, candidate = payload["question"], payload["candidate"]
    required = {"version", "kind", "action", "scope", "criteria"}
    preparing = candidate["action"] == "prepare"
    if preparing:
        required.add("operation")
        if "destination" in candidate:
            required.add("destination")
            if candidate["destination"] not in (
                {"kind": "computer"},
                {"kind": "network"},
                {"kind": "alias"},
            ):
                return invalid()
        if candidate.get("operation") not in ("copy", "move") or "review" in payload:
            return invalid()
    if set(candidate) != required or candidate["scope"] != "library":
        return invalid()
    try:
        fields = candidate["criteria"]
        criteria(fields)
        action, body = proposals.verb(proposals.sentence(question))
        if action != candidate.get(
            "operation", "show"
        ) or proposals.WITHIN_RESULTS.search(body):
            return outcome("clarify", "unverified_meaning")
        body, destination = proposals.transfer_target(action, body)
        if preparing:
            target = (
                {"kind": destination.get("destination_kind", "alias")}
                if destination
                else None
            )
            if candidate.get("destination") != target:
                return outcome("clarify", "unverified_meaning")
        decision = meaning.check(body, fields, action=action)
        result = proposals.edit(action, fields, Criteria(), destination=destination)
        if (
            decision == "conflict"
            or (preparing and decision != "verified")
            or result["status"] != "proposed"
            or capabilities.guide(question, connected=True, profile=bool(args.serial))
        ):
            return outcome("clarify", "unverified_meaning")
        proposal = result["proposal"]
        filters = Criteria(**proposal["criteria"])
    except (ValueError, TypeError, OptimizerError):
        return invalid()

    catalog = capabilities.catalog(connected=True, profile=bool(args.serial))
    tool = catalog.get(candidate["action"], {})
    if (
        not tool.get("available")
        or "criteria" not in tool.get("inputs", [])
        or tool.get("candidate", {}).get("version") != VERSION
        or not catalog.get("files", {}).get("available")
    ):
        return outcome("redirect", "unsupported")
    if decision == "review":
        interpretation = meaning.review(
            args.serial, question, action, candidate["criteria"], Criteria()
        )
        if "review" not in payload:
            return outcome(
                "clarify", "unverified_meaning", interpretation=interpretation
            )
        if not args.serial or payload["review"] != interpretation["review"]:
            return invalid()
    elif "review" in payload:
        return invalid()
    budget = Budget()
    try:
        budget.consult()
        device = adb.select_device(args.serial)
        budget.consult()
        evidence = measure(device, filters)
        if preparing:
            evidence["destination"] = destination_status(
                device.serial, destination, budget
            )
    except (OptimizerError, OSError):
        return outcome("redirect", "device_unavailable", budget=budget.state())
    except OverflowError:
        return outcome("clarify", "result_limit", budget=budget.state())
    return outcome(
        "proposed",
        "ready",
        proposal=proposal,
        evidence=evidence,
        budget=budget.state(),
    )


def destination_status(serial, destination, budget):
    """Only local registrations can match. Planning must recheck the mount."""
    if not destination:
        return {"status": "choose"}
    budget.consult()
    try:
        target = destinations.resolve(
            serial,
            destination["destination_alias"],
            destination.get("destination_kind"),
        )
    except (OptimizerError, OSError, ValueError):
        return {"status": "unresolved"}
    return {"status": "ready", "registration": target["registration"]}
