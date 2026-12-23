"""Tool-free Responses API, with distinct ChatGPT and API billing."""

from __future__ import annotations

import json

from mobopt.assistant import signin
from mobopt.assistant.network import (
    Failure,
    events,
    read_json,
    receiving,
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


def supports_schema(billing, model):
    # The plan's model list does not advertise JSON Schema support.
    return billing == "api" and (model or API_DEFAULT) in TEXT_MODELS


def explain(
    prompt, billing, key, model=None, output_limit=1024, schema=None, dispatched=None
):
    if billing == "plan":
        with receiving() as preflight:
            headers = _headers(signin.access_token())
            if not model:
                catalog = _models(headers, billing)
                if not catalog:
                    raise Failure("model_unavailable")
                model = catalog[0]["id"]
        if preflight:
            return {**preflight, "dispatched": False}
    else:
        headers = _headers(key)
    body = {
        "model": model or API_DEFAULT,
        "store": False,
        "stream": True,
        "input": [{"role": "user", "content": prompt}],
    }
    if billing == "api":
        body["max_output_tokens"] = output_limit
    if schema and supports_schema(billing, model):
        body["text"] = {
            "format": {
                "type": "json_schema",
                "name": "file_filters",
                "schema": schema,
                "strict": True,
            }
        }
    if dispatched:
        dispatched(body["model"])
    with request(
        HOST, "/v1/responses", headers=headers, body=json.dumps(body).encode()
    ) as stream:
        result = read_events(stream, output_limit if billing == "plan" else None)
        return {**result, "requested_model": body["model"]}


def read_events(stream, byte_limit=None):
    # Plan requests use their existing wire format. Bound visible output
    # locally with the same conservative estimate as the input reservation.
    received = 0
    counts = {}
    with receiving() as result:
        for event in events(stream):
            kind = event["type"]
            response = event.get("response", {})
            if response.get("model"):
                result["model"] = response["model"]
            counts.update(response.get("usage") or {})
            result["usage"] = usage(
                counts.get("input_tokens"),
                counts.get("output_tokens"),
                counts.get("total_tokens"),
            )
            if byte_limit and kind == "response.output_text.delta":
                received += len(event["delta"].encode())
                if received > byte_limit:
                    result["truncated"] = True
                    break
            if kind == "response.incomplete":
                if (response.get("incomplete_details") or {}).get(
                    "reason"
                ) == "max_output_tokens":
                    result["truncated"] = True
                    break
                raise Failure("refusal")
            if kind in ("response.failed", "error"):
                code = (response.get("error") or event).get("code", "")
                if code == "rate_limit_exceeded":
                    raise Failure("rate_limit")
                if code in (
                    "subscription_sharing_usage_limit_exceeded",
                    "insufficient_quota",
                ):
                    raise Failure("limit")
                if code in (
                    "subscription_sharing_usage_unavailable",
                    "invalid_api_key",
                ):
                    raise Failure("denied")
                if code in ("model_not_found", "model_not_available"):
                    raise Failure("model_unavailable")
                raise Failure("rejected")
            if kind == "response.completed":
                parts = [
                    part
                    for message in response["output"]
                    if message["type"] == "message"
                    for part in message["content"]
                ]
                if any(part["type"] == "refusal" for part in parts):
                    raise Failure("refusal")
                text = "".join(
                    part["text"] for part in parts if part["type"] == "output_text"
                )
                result["answer"] = text
                result["truncated"] = (
                    byte_limit is not None and len(text.encode()) > byte_limit
                )
                break
    return result
