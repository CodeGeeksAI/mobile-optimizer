"""Provider-only HTTPS. Never follow redirects or return provider errors verbatim."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from http.client import HTTPSConnection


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
        if response.status in (402, 429):
            raise Failure("limit")
        if response.status in (400, 404):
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
            yield json.loads(line[5:])


def tokens(value):
    return value if type(value) is int and 0 <= value < 2**53 else None


def usage(input_tokens, output_tokens, total_tokens=None):
    return {
        "input_tokens": tokens(input_tokens),
        "output_tokens": tokens(output_tokens),
        "total_tokens": tokens(total_tokens),
    }
