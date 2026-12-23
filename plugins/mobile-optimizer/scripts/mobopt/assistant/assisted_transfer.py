"""Remote help stops at public filters. Rebuild the draft only on a local turn."""

from __future__ import annotations

import re
from dataclasses import dataclass

from mobopt.android.file_filters import Criteria
from mobopt.assistant import candidates, disclosure, meaning, proposals, structured
from mobopt.errors import OptimizerError


@dataclass(frozen=True)
class Description:
    question: str
    operation: str
    body: str
    destination: dict
    fields: dict
    unknown: list[str]

    def public_text(self, payload):
        # Even with consent, unknown words might be people, identifiers or
        # folder names. Admit only recognized filter language. Reject replaced
        # literals as well, since the provider cannot check them.
        if self.unknown:
            return None
        body = proposals.search_scope(self.body).strip()
        text = body.casefold()
        safe = meaning.DATE_ORDER.sub("latest", meaning.SIZE_ORDER.sub("largest", text))
        if not all(
            word in proposals.MONTH
            or word in proposals.COUNTS
            or word
            in {"filmati", "filmato", "registrati", "recorded", "excluding", "tranne"}
            or disclosure.routine(word)
            for word in re.split(r"[, ]+", safe)
        ):
            return None
        if disclosure.permitted_question(body, payload) != body:
            return None
        return body

    def checked(self, fields, current, serial):
        candidates.criteria(fields)
        if meaning.check(self.body, fields, action=self.operation) != "verified":
            raise ValueError("unverified transfer criteria")
        binding = meaning.review(serial, self.question, self.operation, fields, current)
        return {"criteria": fields, "binding": binding["review"]}

    def reply(self, reply, current, serial):
        try:
            fields = structured.provider_fields(reply)
            verified = self.checked(fields, current, serial)
        except (OptimizerError, ValueError, TypeError, RecursionError):
            return {"status": "clarify", "reason": "unverified_meaning"}
        return {"status": "filters", "verified_filters": verified}

    def local(self, verified, current, serial):
        if not isinstance(verified, dict) or verified != self.checked(
            verified.get("criteria"), current, serial
        ):
            return {"status": "invalid"}
        return proposals.edit(
            self.operation, verified["criteria"], current, destination=self.destination
        )


def description(question, local):
    """Only unfamiliar descriptions of a fresh library search are eligible."""
    if (
        not local
        or local.get("status") != "clarify"
        or local.get("reason") not in {None, "unfamiliar"}
        or local.get("choices")
        or local.get("missing")
    ):
        return None
    original = local.get("previous_question", question)
    action, body = proposals.verb(proposals.sentence(original))
    if action not in {"copy", "move"} or proposals.WITHIN_RESULTS.search(body):
        return None
    body, destination = proposals.transfer_target(action, body)
    evidence = meaning.inspect(body)
    if (
        not evidence
        or not evidence[0]
        or not proposals.FILE_TOPIC.search(body.casefold())
    ):
        return None
    fields, unknown = evidence
    candidates.criteria(fields)
    if proposals.edit(action, fields, Criteria())["status"] != "proposed":
        return None
    return Description(original, action, body, destination, fields, unknown)
