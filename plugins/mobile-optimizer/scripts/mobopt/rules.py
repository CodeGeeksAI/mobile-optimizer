"""Rule files shipped with the plugin: what is safe to suggest, what is protected.

Rules are data, not code, so support for one more phone brand is a JSON file.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

DATA_DIRECTORY = Path(__file__).resolve().parents[2] / "data"
VENDOR_NAME = re.compile(r"[a-z0-9]+")


def load(relative_path: str):
    return json.loads((DATA_DIRECTORY / relative_path).read_text(encoding="utf-8"))


def vendor_rules(manufacturer: str) -> dict:
    """Rules of one phone brand; empty when the brand has no rule file yet."""
    name = manufacturer.strip().lower()
    path = DATA_DIRECTORY / "vendors" / f"{name}.json"
    if not VENDOR_NAME.fullmatch(name) or not path.is_file():
        return {}
    return load(f"vendors/{name}.json")


def cleanup_rules(manufacturer: str) -> list[dict]:
    return load("cleanup_rules.json") + vendor_rules(manufacturer).get("cleanup", [])


def protected_packages() -> dict:
    return load("protected_packages.json")
