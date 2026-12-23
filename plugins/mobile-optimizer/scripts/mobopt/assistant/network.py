"""Provider-only HTTPS. Never follow redirects or return provider errors verbatim."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from http.client import HTTPException, HTTPSConnection

from mobopt.assistant import candidates


class Failure(Exception):
    """Only these local codes cross the UI boundary."""


@contextmanager
def request(host, path, *, headers=None, body=None):
    connection = HTTPSConnection(host, timeout=40)
    try:
        connection.request("POST" if body else "GET", path, body, headers or {})
        response = connection.getresponse()
        if response.status in (401, 403):
            raise Failure("denied")
        if response.status == 429:
            raise Failure("rate_limit")
        if response.status == 402:
            raise Failure("limit")
        if response.status == 404:
            raise Failure("model_unavailable")
        if response.status == 400:
            raise Failure("rejected")
        if response.status != 200:
            raise Failure("network")
        yield response
    finally:
        connection.close()


def read_json(host, path, **options):
    with request(host, path, **options) as response:
        return json.load(response)


def valid_model(value):
    return isinstance(value, str) and re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}", value
    )


def events(stream):
    for line in stream:
        if line.startswith(b"data:") and line[5:].strip() != b"[DONE]":
            event = json.loads(line[5:], object_pairs_hook=candidates.unique_keys)
            if not isinstance(event, dict) or not isinstance(event.get("type"), str):
                raise Failure("malformed")
            yield event
    raise Failure("disconnect")


@contextmanager
def receiving():
    """Keep model and cumulative counts even when a stream ends abnormally."""
    receipt = {}
    try:
        yield receipt
    except Failure as error:
        receipt["failure"] = str(error)
    except TimeoutError:
        receipt["failure"] = "timeout"
    except (OSError, HTTPException):
        receipt["failure"] = "disconnect"
    except (TypeError, ValueError, AttributeError, KeyError, RecursionError):
        receipt["failure"] = "malformed"


def tokens(value):
    return value if type(value) is int and 0 <= value < 2**53 else None


def usage(input_tokens, output_tokens, total_tokens=None):
    return {
        "input_tokens": tokens(input_tokens),
        "output_tokens": tokens(output_tokens),
        "total_tokens": tokens(total_tokens),
    }
