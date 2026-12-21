"""Tool-free Responses API, with distinct ChatGPT and API billing."""

from __future__ import annotations

import json

from mobopt.assistant import signin
from mobopt.assistant.network import (
    Failure,
    events,
    read_json,
    request,
    usage,
    valid_model,
)

HOST = "api.openai.com"


def _headers(token):
    return {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}


API_DEFAULT = "gpt-5.4-mini"
# The API model catalog also lists models for non-text endpoints.
TEXT_MODELS = {
    "gpt-6.3-astra": "GPT-6.3 Astra",
    "gpt-6.2-sol": "GPT-6.2 Sol",
    API_DEFAULT: "GPT-5.4 mini",
}


def _models(headers, billing):
    catalog = read_json(HOST, "/v1/models", headers=headers)
    if billing == "plan":
        return [
            {"id": item["slug"], "name": item.get("display_name") or item["slug"]}
            for item in catalog["models"]
            if item.get("visibility") == "list" and valid_model(item.get("slug"))
        ]
    return [
        {"id": item["id"], "name": TEXT_MODELS[item["id"]]}
        for item in catalog["data"]
        if item.get("id") in TEXT_MODELS
    ]


def models(billing, key):
    token = signin.access_token() if billing == "plan" else key
    return _models(_headers(token), billing)


def explain(prompt, billing, key, model=None, output_limit=1024):
    token = signin.access_token() if billing == "plan" else key
    headers = _headers(token)
    if not model and billing == "plan":
        catalog = _models(headers, billing)
        if not catalog:
            raise Failure("rejected")
        model = catalog[0]["id"]
    body = {
        "model": model or API_DEFAULT,
        "store": False,
        "stream": True,
        "input": [{"role": "user", "content": prompt}],
    }
    if billing == "api":
        body["max_output_tokens"] = output_limit
    with request(
        HOST, "/v1/responses", headers=headers, body=json.dumps(body).encode()
    ) as stream:
        return read_events(stream, output_limit if billing == "plan" else None)


def read_events(stream, byte_limit=None):
    # Plan requests use their existing wire format. Bound visible output
    # locally with the same conservative estimate as the input reservation.
    received = 0
    for event in events(stream):
        if byte_limit and event["type"] == "response.output_text.delta":
            received += len(event["delta"].encode())
            if received > byte_limit:
                return {"truncated": True}
        response = event.get("response", {})
        if (
            event["type"] == "response.incomplete"
            and (response.get("incomplete_details") or {}).get("reason")
            == "max_output_tokens"
        ):
            return {
                "truncated": True,
                "model": response.get("model"),
                "usage": response.get("usage"),
            }
        if event["type"] in ("response.failed", "response.incomplete", "error"):
            code = (response.get("error") or event).get("code", "")
            if code in (
                "subscription_sharing_usage_limit_exceeded",
                "rate_limit_exceeded",
                "insufficient_quota",
            ):
                raise Failure("limit")
            if code in ("subscription_sharing_usage_unavailable", "invalid_api_key"):
                raise Failure("denied")
            raise Failure("rejected")
        if event["type"] == "response.completed":
            text = "".join(
                part["text"]
                for message in response["output"]
                if message["type"] == "message"
                for part in message["content"]
                if part["type"] == "output_text"
            )
            measured = response.get("usage") or {}
            return {
                "answer": text,
                "truncated": byte_limit is not None and len(text.encode()) > byte_limit,
                "model": response.get("model"),
                "usage": usage(
                    measured.get("input_tokens"),
                    measured.get("output_tokens"),
                    measured.get("total_tokens"),
                ),
            }
    raise Failure("network")
