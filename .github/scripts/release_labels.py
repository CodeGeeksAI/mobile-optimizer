#!/usr/bin/env python3
"""Require exactly one release label and report its version bump."""

import json
import os
import sys


def main() -> int:
    try:
        labels = json.loads(os.environ["PR_LABELS"])
        if not isinstance(labels, list) or not all(
            isinstance(item, str) for item in labels
        ):
            raise ValueError("PR_LABELS must be a JSON array of strings")
        release_types = {
            "major_release": "major",
            "minor_release": "minor",
            "patch_release": "patch",
            "no_release": "none",
        }
        selected = sorted(release_types.keys() & set(labels))
        if len(selected) != 1:
            found = ", ".join(selected) or "none"
            allowed = ", ".join(release_types)
            raise ValueError(
                f"Choose exactly one release label ({allowed}). Found: {found}."
            )
        release = release_types[selected[0]]
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write(
                f"release_type={release}\nshould_release={str(release != 'none').lower()}\n"
            )
    except (KeyError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Release type: {release}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
