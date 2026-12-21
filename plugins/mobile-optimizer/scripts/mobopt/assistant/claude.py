"""Embedded access uses Claude Messages with a personal developer API key.

Claude Code handles its own subscription sign-in. Never open its credentials.
https://code.claude.com/docs/en/legal-and-compliance
"""

from __future__ import annotations

import json

from mobopt.assistant.network import (
    Failure,
    events,
    read_json,
    request,
    tokens,
    usage,
    valid_model,
)

HOST = "api.anthropic.com"


def headers(billing, key):
    if billing != "api":
        raise Failure("unsupported")
    return {
        "Content-Type": "application/json",
        "anthropic-version": "2026-10-21",
        "x-api-key": key,
    }


def models(billing, key):
    data = read_json(
        HOST, "/v1/models?lifecycle%5B%5D=active", headers=headers(billing, key)
    )
    return [
        {"id": item["id"], "name": item.get("display_name") or item["id"]}
        for item in data["data"]
        if valid_model(item.get("id"))
    ]


def explain(prompt, billing, key, model=None, output_limit=1024):
    body = json.dumps(
        {
            "model": model or "claude-haiku-5-5",
            "max_tokens": output_limit,
            "stream": True,
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode()
    with request(
        HOST, "/v1/messages", headers=headers(billing, key), body=body
    ) as stream:
        return read_events(stream)


def read_events(stream):
    model = None
    stop = None
    measured = {}
    text = []
    for event in events(stream):
        kind = event["type"]
        if kind == "error":
            code = event.get("error", {}).get("type")
            if code == "rate_limit_error":
                raise Failure("limit")
            if code in {"authentication_error", "permission_error"}:
                raise Failure("denied")
            raise Failure("rejected")
        if kind == "message_start":
            message = event["message"]
            model = message.get("model")
            measured = message.get("usage") or {}
        elif (
            kind == "content_block_delta" and event["delta"].get("type") == "text_delta"
        ):
            text.append(event["delta"]["text"])
        elif kind == "message_delta":
            stop = event.get("delta", {}).get("stop_reason") or stop
            # Deltas contain cumulative fields. Missing fields keep their last value.
            measured.update(event.get("usage") or {})
        elif kind == "message_stop":
            if stop not in {"end_turn", "max_tokens"}:
                raise Failure("rejected")
            input_tokens = tokens(measured.get("input_tokens"))
            output_tokens = tokens(measured.get("output_tokens"))
            if input_tokens is not None:
                input_tokens += sum(
                    tokens(measured.get(field)) or 0
                    for field in (
                        "cache_creation_input_tokens",
                        "cache_read_input_tokens",
                    )
                )
            total = (
                input_tokens + output_tokens
                if input_tokens is not None and output_tokens is not None
                else None
            )
            return {
                "answer": "".join(text),
                "truncated": stop == "max_tokens",
                "model": model,
                "usage": usage(input_tokens, output_tokens, total),
            }
    raise Failure("network")
