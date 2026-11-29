#!/usr/bin/env python3
"""Select exact PR release labels with major > minor > patch precedence."""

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
        release = next(
            (
                kind
                for kind in ("major", "minor", "patch")
                if f"{kind}_release" in labels
            ),
            "none",
        )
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
