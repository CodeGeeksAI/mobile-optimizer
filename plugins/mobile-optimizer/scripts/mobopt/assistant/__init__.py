"""Storage explanations and constrained proposals. Never execute returned text."""

from __future__ import annotations

import json
import re
import shutil
import sys
from datetime import datetime
from http.client import HTTPException
from subprocess import SubprocessError

from mobopt import sessions
from mobopt.android.file_filters import Criteria
from mobopt.assistant import (
    capabilities,
    claude,
    codex,
    disclosure,
    investigation,
    observations,
    phrases,
    proposals,
    signin,
    space_goal,
    validation,
)
from mobopt.assistant.budget import Budget, BudgetLimit, WAIT_MS
from mobopt.assistant.network import Failure, valid_model
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table, human_size

PROVIDERS = {"codex": codex, "claude": claude}
ERRORS = {
    "disconnected": "No usable local ChatGPT session. Connect to continue.",
    "credentials": "Connect the selected account or enter its personal API key.",
    "prerequisite": "Check the system browser and OpenSSL installation.",
    "denied": "Authorization declined or expired. Reconnect this account.",
    "limit": "Usage limit reached. Retry later on the same billing method.",
    "network": "Connection interrupted. Check the network and retry.",
    "cancelled": "Connection cancelled. Start again when ready.",
    "rejected": "The provider could not complete this request. Check the model or retry.",
    "private": "Remove paths, credentials, transcripts and device identifiers.",
    "invalid": "Provide a question and the measured storage report as JSON on stdin.",
    "clarify": "Which files should be shown or selected? Specify a type, year or filename.",
    "content": "Content recognition is unavailable. Try an explicit filename instead. No media was shared.",
    "message": "A file date cannot prove message delivery. Try the app file date instead.",
    "unsupported": (
        "Use subscription sign-in in the official Claude Code client. "
        "Embedded Claude requires an explicitly selected personal developer API key."
    ),
}


def arguments(commands):
    parser = commands.add_parser(
        "assistant", help="propose editable file filters or explain measured storage"
    )
    parser.add_argument(
        "step",
        choices=[
            "status",
            "connect",
            "models",
            "explain",
            "propose",
            "estimate",
            "phrases",
        ],
    )
    parser.add_argument("--provider", choices=list(PROVIDERS))
    parser.add_argument("--billing", choices=["plan", "api"])
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="send the question or confirm a local phrase edit",
    )


def number(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise Failure("invalid")
    return value


def checked_text(value, limit, failure):
    # Match the conversation store. Truncation could drop a trailing exclusion.
    if (
        not isinstance(value, str)
        or len(value) > limit
        or not value.strip()
        or any(not c.isprintable() and c not in "\r\n\t" for c in value)
    ):
        raise Failure(failure)
    return value.strip()


def context(payload):
    report = payload["report"]
    question = checked_text(payload["question"], 1600, "invalid")
    shared = {
        "question": disclosure.permitted_question(question, payload),
        "total_bytes": number(report["total_bytes"]),
        "free_bytes": number(report["free_bytes"]),
    }
    if shared["free_bytes"] > shared["total_bytes"]:
        raise Failure("invalid")
    measured_at = report.get("measured_at")
    if measured_at is not None:
        if not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{6})?\+00:00",
            measured_at,
        ):
            raise Failure("invalid")
        datetime.fromisoformat(measured_at)
        shared["measured_at"] = measured_at
    if report.get("historical") is True:
        if measured_at is None:
            raise Failure("invalid")
        shared["historical"] = True
    files = report.get("files") or {}
    if files.get("status") in ("complete", "partial", "unavailable"):
        shared["coverage"] = files["status"]
        shared["categories"] = [
            {
                "name": row["name"],
                "count": number(row["count"]),
                "bytes": number(row["bytes"]),
            }
            for row in files.get("categories", [])
            if row["name"] in observations.CATEGORIES
        ]
    return shared


def perform(args, payload):
    if args.step == "status":
        if (args.provider, args.billing) != ("codex", "plan"):
            raise Failure("unsupported")
        return {"status": "connected" if signin.session_available() else "disconnected"}
    if args.step == "estimate":
        return space_goal.estimate(payload)
    proposing = args.step == "propose"
    if proposing or args.step == "explain":
        question = checked_text(payload["question"], 1600, "invalid")
        report = payload.get("report", {})
        serial = report.get("serial") or args.serial
        if args.serial:
            report = {**report, "serial": serial}
            payload = {**payload, "report": report}
        if args.serial and serial and args.serial != serial:
            raise Failure("invalid")
        profile = isinstance(serial, str) and bool(serial.strip())
        if profile:
            sessions.bind_phone(serial)
        historical = report.get("historical", False)
        connected = payload.get("connected", profile) is True and historical is False
        guidance = capabilities.guide(question, connected=connected, profile=profile)
        if guidance:
            return guidance
        if result := investigation.investigate(
            question, serial, connected and profile, payload
        ):
            return result
        if proposing and (historical or payload.get("connected") is False):
            return capabilities.unavailable(question)
    if proposing:
        current = Criteria(**payload.get("criteria", {}))
        previous = payload.get("previous_question")
        visible = payload.get("visible_count")
        local = proposals.local(
            question,
            current,
            number(payload.get("selection_count", 0)),
            visible_count=number(visible) if visible is not None else None,
            same_set=payload.get("same_set") is True,
            previous_question=checked_text(previous, 1600, "invalid")
            if previous is not None
            else None,
        )
        if connected and profile and previous is None:
            if learned := phrases.lookup(serial, question, local):
                return learned
        if local is not None:
            if (
                local.get("proposal", {}).get("action") != "explain"
                or not args.provider
            ):
                return local
            proposing = False
        elif not args.provider and not args.billing:
            return {"status": "clarify"}
    if not args.provider or not args.billing:
        raise Failure("invalid")
    if args.provider == "claude" and args.billing != "api":
        raise Failure("unsupported")
    if args.step in ("explain", "propose"):
        catalog = capabilities.catalog(connected=connected, profile=profile)
        instruction = observations.INSTRUCTION
        if proposing:
            if not profile or not catalog.get("files", {}).get("available"):
                return capabilities.unavailable(question)
            request = validation.request(question, current, catalog)
            if request is None:
                return {"status": "clarify"}
            instruction = validation.instruction(request[0])
        observations_local = context(payload)
        if proposing:
            shared = {"question": observations_local["question"]}
        elif not capabilities.storage_request(question):
            return capabilities.redirect(question.casefold())
        else:
            shared = observations.for_provider(observations_local)
        budget = Budget.load(payload)
        if budget.correcting:
            if not proposing or not budget.calls:
                raise Failure("invalid")
            instruction = (
                "Recheck the action and each exact clause. The previous proposal "
                "failed local validation. Do not add or omit filters.\n" + instruction
            )
        prompt = instruction + json.dumps(shared, ensure_ascii=False)
        review = disclosure.preview(
            args, payload, shared, prompt, PROVIDERS[args.provider].HOST
        )
        if review:
            return review
    key = payload.get("api_key", "")
    if args.billing == "api" and not (
        key and key.isascii() and key.isprintable() and not key.isspace()
    ):
        raise Failure("credentials")
    if args.step == "connect":
        if args.billing == "plan":
            signin.connect()
        return {
            "status": "connected",
            "client_installed": shutil.which(args.provider) is not None,
        }
    provider = PROVIDERS[args.provider]
    if args.step == "models":
        return {"status": "available", "models": provider.models(args.billing, key)}
    model = payload.get("model")
    before = budget.calls
    measured = None
    reported = None
    reason = None
    try:
        answer, measured = budget.dispatch(
            prompt,
            lambda output: provider.explain(prompt, args.billing, key, model, output),
        )
        reported = answer.get("model")
        if budget.wait_ms >= WAIT_MS:
            raise BudgetLimit("wait")
        if answer.get("truncated") or budget.tokens > budget.token_limit:
            raise BudgetLimit("tokens")
        reply = checked_text(answer.get("answer"), 64000, "rejected")
        if proposing:
            result = validation.validated_reply(request, reply, current)
            budget.correcting = result["status"] == "clarify"
        else:
            result = {
                "status": "answered",
                "answer": observations.render(question, observations_local, reply),
            }
    except BudgetLimit as error:
        reason = str(error)
        result = {"status": "limit"}
    except Failure as error:
        if str(error) not in {"limit", "network"} and measured is None:
            raise
        result = {"status": str(error) if str(error) in ERRORS else "rejected"}
        if str(error) == "limit":
            reason = "provider"
    except (OSError, SubprocessError, HTTPException):
        result = {"status": "network"}

    # Provider fields can never override local status, billing or proposal.
    result["budget"] = budget.state()
    if budget.calls > before:
        result.update(
            shared=shared,
            model=reported if valid_model(reported) else None,
            usage=measured,
            estimated_cost_usd=None,
        )
    if result["status"] in {"limit", "network", "clarify"}:
        result["limit_reason"] = reason or budget.exhausted()
        if not proposing:
            result["partial"] = observations.render(question, observations_local, "{}")
    return result


def provider_request(args):
    try:
        # Keep prompts and keys off the command line and out of shell history.
        payload = (
            {}
            if args.step == "status"
            or (args.step == "connect" and args.billing == "plan")
            else json.load(sys.stdin)
        )
        outcome = perform(args, payload)
    except Failure as error:
        outcome = {"status": str(error) if str(error) in ERRORS else "rejected"}
    except (OSError, SubprocessError, HTTPException):
        outcome = {"status": "network"}
    except (
        KeyError,
        ValueError,
        IndexError,
        TypeError,
        AttributeError,
        OptimizerError,
    ):
        outcome = {"status": "invalid"}
    return outcome


def run(args):
    if args.step == "phrases":
        if args.provider or args.billing:
            raise OptimizerError("omit provider and billing for local phrases")
        try:
            payload = json.load(sys.stdin)
            outcome = phrases.manage(args.serial, payload, args.confirm)
        except OSError as error:
            raise OptimizerError(
                "check local phrase storage permissions and free space"
            ) from error
        except (
            Failure,
            KeyError,
            ValueError,
            TypeError,
            IndexError,
            AttributeError,
        ) as error:
            raise OptimizerError(phrases.INVALID) from error
    else:
        outcome = provider_request(args)
    data = {"provider": args.provider, "billing": args.billing, **outcome}
    title = (
        "File assistant" if args.step in {"propose", "phrases"} else "Storage assistant"
    )
    report = Report(title, data=data)
    if args.provider:
        report.notes.append(f"Provider: {args.provider}. Billing: {args.billing}.")
    if args.step == "phrases":
        if data["status"] == "review":
            reviewer = "operator" if payload.get("scope") == "professional" else "owner"
            report.notes.append(
                data["pattern"] + " → " + json.dumps(data["interpretation"])
            )
            report.notes.append(
                f'Only after the {reviewer} confirms this meaning, use --confirm, action "save" '
                f'and add "review": "{data["review"]}". No file operation is approved.'
            )
        elif data["status"] == "phrases":
            if "patterns" in data:
                report.notes.append(
                    "Choose a professional shortcut shared across customer sessions. "
                    + ", ".join(data["patterns"])
                )
            report.notes.append(json.dumps(data["rules"], ensure_ascii=False))
    elif data["status"] in ("help", "redirect"):
        report.notes.append(data["answer"])
        if data.get("capabilities", {}).get("files", {}).get("available"):
            report.notes.append("Browse files with: files scan")
    elif data.get("choices"):
        report.notes.append(data["answer"])
        report.notes.extend(choice["label"] for choice in data["choices"])
        report.notes.append(
            "Repeat with previous_question and the chosen reply as question."
        )
    elif data["status"] == "preview":
        report.notes.append(
            f"Preview only. Recipient: {data['recipient']}. Model: {data['model'] or 'automatic'}. "
            "Detection can miss personal details. Review exactly what would be sent: "
            + json.dumps(data["shared"], ensure_ascii=False)
        )
        report.notes.append(
            "Only after approval, repeat with --confirm and add this field to stdin: "
            f'"consent": "{data["disclosure_id"]}". Decline by staying local.'
        )
    elif data.get("investigation"):
        if data.get("answer"):
            report.notes.append(data["answer"])
        if data["investigation"]["checks"].get("files", {}).get("count"):
            report.notes.append(
                "Review files scan results against the proposed view by ID, size "
                "and modification time. Adjust the list before preparing any operation."
            )
    elif data["status"] == "estimated":
        report.notes.append(
            f"Estimated recovery: {human_size(data['estimated_bytes'])}. "
            f"Shortfall: {human_size(data['shortfall_bytes'])}. "
            "Refine the selection to change this estimate. No transfer started."
        )
    elif data["status"] == "available":
        report.tables.append(
            Table(
                "Model candidates",
                [Column("Name"), Column("ID")],
                [[item["name"], item["id"]] for item in data["models"]],
            )
        )
        report.notes.append("The provider confirms access when a request completes.")
    elif data["status"] == "proposed":
        if data.get("learned"):
            report.notes.append(
                "Saved phrase. Scan this phone again and prepare a new review."
            )
        report.notes.append(
            "Editable suggestion only. No operation approved or started."
        )
        report.notes.append(json.dumps(data["proposal"], ensure_ascii=False))
    elif data["status"] == "answered":
        report.notes.append(data["answer"])
    else:
        report.notes.append(
            ERRORS.get(data["status"], "Connected. No inference requested.")
        )
        if args.step in ("explain", "propose") and data["status"] in {
            "clarify",
            "disconnected",
            "credentials",
            "denied",
            "network",
            "rejected",
        }:
            report.notes.append(
                "Try the local file filters or ask “Show the 5 largest videos”."
            )
    if budget := data.get("budget"):
        if partial := data.get("partial"):
            report.notes.append(partial)
        if data.get("limit_reason") == "consultations":
            report.notes.append(
                "Local check limit reached. To continue, check this phone and "
                "resubmit the question without budget to refresh the measurements."
            )
        elif reason := data.get("limit_reason"):
            remaining = (
                "storage comparison" if data.get("partial") else "filter verification"
            )
            report.notes.append(
                f"Stopped ({reason}). Local checks complete. Pending: {remaining}. "
                "To continue, review the current request and resubmit without budget or consent."
            )
        elif data["status"] in {"network", "clarify"}:
            report.notes.append(
                "To retry once, repeat with this budget and no consent: "
                + json.dumps(budget)
            )
        report.notes.append(
            f"Calls: {budget['calls']}. Provider wait: {budget['wait_ms']} ms. "
            f"Tokens including reservations: {budget['tokens']} / {budget['token_limit']}."
        )
    if data.get("usage"):
        unavailable = "unavailable"
        report.notes.append("Reported model: " + (data.get("model") or unavailable))
        for field in ("input_tokens", "output_tokens", "total_tokens"):
            value = data["usage"].get(field)
            report.notes.append(
                f"{field.replace('_', ' ').capitalize()}: {unavailable if value is None else value}"
            )
    return report
