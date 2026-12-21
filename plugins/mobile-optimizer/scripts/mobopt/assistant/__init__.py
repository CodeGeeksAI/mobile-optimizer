"""Storage explanations and constrained proposals. Never execute returned text."""

from __future__ import annotations

import json
import re
import shutil
import sys
from http.client import HTTPException
from subprocess import SubprocessError

from mobopt.android.file_filters import Criteria
from mobopt.assistant import claude, codex, proposals, signin, space_goal
from mobopt.assistant.network import Failure, valid_model
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table, human_size

PROVIDERS = {"codex": codex, "claude": claude}
CATEGORIES = {
    "Images",
    "Videos",
    "Audio",
    "Documents",
    "Archives",
    "App installers",
    "Other",
}
INSTRUCTION = (
    "Explain the measured Android storage in plain text, in the language of the question. "
    "Use only these byte counts. File categories cover listed files only. "
    "For a historical measurement, cite measured_at and explain that current space requires reconnecting. "
    "Distinguish partial coverage. Never claim to inspect, select or change files. "
    "Do not give commands or links. No tools are available.\n"
)
ERRORS = {
    "disconnected": "No usable local ChatGPT session. Connect to continue.",
    "credentials": "Connect the selected account or enter its personal API key.",
    "prerequisite": "Check the system browser and OpenSSL installation.",
    "denied": "Authorization declined or expired. Reconnect this account.",
    "limit": "Usage limit reached. Retry later on the same billing method.",
    "network": "Connection interrupted. Check the network and retry.",
    "cancelled": "Connection cancelled. Start again when ready.",
    "rejected": "The provider could not complete this request. Check the model or retry.",
    "private": "Remove paths, file names and device identifiers from your question.",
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
        choices=["status", "connect", "models", "explain", "propose", "estimate"],
    )
    parser.add_argument("--provider", choices=list(PROVIDERS))
    parser.add_argument("--billing", choices=["plan", "api"])
    parser.add_argument(
        "--confirm", action="store_true", help="send the question and aggregates"
    )


def number(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise Failure("invalid")
    return value


def context(payload):
    report = payload["report"]
    question = payload["question"].strip()
    if not question or len(question) > 1600:
        raise Failure("invalid")
    serial = report.get("serial")
    if (serial and serial.casefold() in question.casefold()) or re.search(
        r"[/\\]|\b\S+\.[a-zA-Z0-9]{2,6}\b|\bsk-\S+", question
    ):
        raise Failure("private")
    shared = {
        "question": question,
        "total_bytes": number(report["total_bytes"]),
        "free_bytes": number(report["free_bytes"]),
    }
    measured_at = report.get("measured_at")
    if measured_at is not None:
        if not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{6})?\+00:00",
            measured_at,
        ):
            raise Failure("invalid")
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
            if row["name"] in CATEGORIES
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
    if proposing:
        question = payload["question"].strip()
        if not question or len(question) > 1600:
            raise Failure("invalid")
        current = Criteria(**payload.get("criteria", {}))
        local = proposals.local(
            question, current, number(payload.get("selection_count", 0))
        )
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
        shared = context(payload)
        if proposing:
            shared = {"question": shared["question"]}
        if not args.confirm:
            return {"status": "preview", "shared": shared}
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
    if model is not None and not valid_model(model):
        raise Failure("rejected")
    prompt = (proposals.INSTRUCTION if proposing else INSTRUCTION) + json.dumps(
        shared, ensure_ascii=False
    )
    answer = provider.explain(prompt, args.billing, key, model)
    answer["estimated_cost_usd"] = None
    if not answer["answer"].strip():
        raise Failure("rejected")
    if proposing:
        result = proposals.validated_reply(question, answer.pop("answer"), current)
        return {**result, "shared": shared, **answer}
    return {"status": "answered", "shared": shared, **answer}


def run(args):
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
        outcome = {"status": str(error)}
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
    data = {"provider": args.provider, "billing": args.billing, **outcome}
    report = Report(
        "File assistant" if args.step == "propose" else "Storage assistant", data=data
    )
    if args.provider:
        report.notes.append(f"Provider: {args.provider}. Billing: {args.billing}.")
    if data["status"] == "preview":
        report.notes.append(
            "Preview only. Add --confirm to send: "
            + json.dumps(data["shared"], ensure_ascii=False)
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
        report.notes.append(
            "Editable suggestion only. No operation approved or started."
        )
        report.notes.append(json.dumps(data["proposal"], ensure_ascii=False))
    elif data["status"] == "answered":
        report.notes.append("Untrusted explanation (no actions): " + data["answer"])
    else:
        report.notes.append(
            ERRORS.get(data["status"], "Connected. No inference requested.")
        )
    if "usage" in data:
        unavailable = "unavailable"
        report.notes.append("Reported model: " + (data.get("model") or unavailable))
        for field in ("input_tokens", "output_tokens", "total_tokens"):
            value = data["usage"].get(field)
            report.notes.append(
                f"{field.replace('_', ' ').capitalize()}: {unavailable if value is None else value}"
            )
    return report
