"""Run a desktop request against the plugin with a scripted response, offline."""

import io
import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))


def run():
    from mobopt.assistant import claude, codex
    from mobopt.cli import main

    provider, route = sys.argv[1:]
    adapter = {"codex": codex, "claude": claude}[provider]
    payload = json.load(sys.stdin)
    if route == "api":
        payload["api_key"] = "invented"

    def reply(prompt, billing, *args):
        assert billing == route
        shared = json.loads(prompt.splitlines()[-1])
        assert set(shared) == {"question"}
        fields = {
            "the two heaviest images": {"category": "image", "largest": 2},
            "Show the five bulkiest videos": {"category": "video", "largest": 5},
            "Mostrami i cinque video più voluminosi": {
                "category": "video",
                "largest": 5,
            },
        }[shared["question"]]
        return {
            "answer": json.dumps(
                {"kind": "criteria", "version": 1, "criteria": fields}
            ),
            "usage": {"input_tokens": 15, "output_tokens": 4, "total_tokens": 19},
        }

    with (
        patch.object(adapter, "explain", reply),
        patch.object(sys, "stdin", io.StringIO(json.dumps(payload))),
    ):
        return main(
            [
                "--json",
                "assistant",
                "propose",
                "--provider",
                provider,
                "--billing",
                route,
                "--confirm",
            ]
        )


if __name__ == "__main__":
    sys.exit(run())
