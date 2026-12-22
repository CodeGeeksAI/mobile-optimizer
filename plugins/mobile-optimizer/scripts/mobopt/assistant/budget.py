"""One explicit provider attempt at a time. Never include a ledger in a prompt."""

from __future__ import annotations

import math
import threading
from concurrent.futures import Future, wait
from dataclasses import asdict, dataclass
from time import monotonic

from mobopt.assistant.network import Failure, usage

DEFAULT_TOKENS = 10_000
WAIT_MS = 60_000
MAX_CALLS = 3
MAX_CONSULTATIONS = 10


class BudgetLimit(Exception):
    """Stop before another consultation or provider call."""


@dataclass
class Budget:
    token_limit: int = DEFAULT_TOKENS
    tokens: int = 0
    calls: int = 0
    wait_ms: int = 0
    consultations: int = 0
    correcting: bool = False
    corrected: bool = False

    @classmethod
    def load(cls, payload):
        state = payload.get("budget")
        limit = payload.get("token_limit")
        budget = (
            cls(**state)
            if state is not None
            else cls(token_limit=limit if limit is not None else DEFAULT_TOKENS)
        )
        for field, value in budget.state().items():
            if field in {"correcting", "corrected"}:
                if type(value) is not bool:
                    raise Failure("invalid")
            elif type(value) is not int or value < 0:
                raise Failure("invalid")
        if not 1 <= budget.token_limit <= 1_000_000:
            raise Failure("invalid")
        return budget

    def state(self):
        return asdict(self)

    def consult(self):
        """Charge once before each read-only tool, including a whole batch scan."""
        if self.consultations >= MAX_CONSULTATIONS:
            raise BudgetLimit("consultations")
        self.consultations += 1

    def exhausted(self):
        if self.wait_ms >= WAIT_MS:
            return "wait"
        if self.tokens >= self.token_limit:
            return "tokens"
        if self.calls >= MAX_CALLS:
            return "calls"
        if self.corrected:
            return "correction"

    def dispatch(self, prompt, send, *, schema_bytes=0):
        reason = self.exhausted()
        if reason:
            raise BudgetLimit(reason)
        # Reserve one token per UTF-8 byte plus message framing. Include the
        # whole output allowance until final provider counts replace it.
        context = len(prompt.encode()) + schema_bytes + 64
        output = min(1024, self.token_limit - self.tokens - context)
        if output < 16:
            raise BudgetLimit("tokens")
        reserved = context + output
        self.tokens += reserved
        self.calls += 1
        self.corrected = self.correcting
        self.correcting = False
        remaining = (WAIT_MS - self.wait_ms) / 1000
        start = monotonic()
        try:
            answer = bounded_call(send, output, remaining)
        except BudgetLimit:
            self.wait_ms = WAIT_MS
            raise BudgetLimit("wait") from None
        finally:
            elapsed = math.ceil((monotonic() - start) * 1000)
            self.wait_ms = min(WAIT_MS, self.wait_ms + elapsed)

        if answer.get("dispatched") is False:
            # A local sign-in or model lookup failed before any inference.
            self.tokens -= reserved
            self.calls -= 1
            self.correcting, self.corrected = self.corrected, False
            return answer, None
        counts = answer.get("usage") or {}
        measured = usage(
            counts.get("input_tokens"),
            counts.get("output_tokens"),
            counts.get("total_tokens"),
        )
        total = measured["total_tokens"]
        if (
            measured["input_tokens"] is not None
            and measured["output_tokens"] is not None
        ):
            total = max(
                total or 0, measured["input_tokens"] + measured["output_tokens"]
            )
            measured["total_tokens"] = total
        if total is not None:
            self.tokens += total - reserved
        else:
            # Partial counts can reveal a larger cost than the reservation.
            self.tokens += max(0, (measured["input_tokens"] or 0) - context)
            self.tokens += max(0, (measured["output_tokens"] or 0) - output)
        return answer, measured


def bounded_call(send, output, seconds):
    # A socket timeout resets after every read. A trickling stream must not
    # keep this one-request CLI process alive beyond the remaining deadline.
    result = Future()

    def run():
        try:
            result.set_result(send(output))
        except BaseException as error:
            result.set_exception(error)

    threading.Thread(target=run, daemon=True).start()
    if not wait([result], timeout=seconds).done:
        raise BudgetLimit("wait")
    return result.result()
