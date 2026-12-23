"""Exercise a relocated app without any real device, toolchain PATH or account."""

import json
import platform
import subprocess
import tempfile
import time
from pathlib import Path

from package_macos import APP, ENGINE, PYTHON


def smoke(root: Path) -> None:
    app = root / APP.name
    subprocess.run(["ditto", APP, app], check=True)
    engine = app / ENGINE
    python = engine / PYTHON
    for path in [python, app]:
        subprocess.run(["codesign", "--verify", "--strict", path], check=True)
    state = root / "Optimizer home"
    empty = root / "empty path"
    empty.mkdir()
    env = {"HOME": str(root), "MOBILE_OPTIMIZER_HOME": str(state), "PATH": str(empty)}
    common = {"cwd": root, "env": env, "timeout": 25}
    command = [
        python,
        "-E",
        "-S",
        "-B",
        engine / "scripts/mobile_optimizer.py",
        "--json",
    ]

    def expect(status, *args):
        process = subprocess.run([*command, *args], **common, capture_output=True)
        data = json.loads(process.stdout)["data"]
        if data.get("status") != status or process.returncode not in (0, 2):
            raise SystemExit(f"Unexpected result for {args}, expected {status}")
        print(f"{platform.machine()}: {status}")

    subprocess.run(
        [
            python,
            "-I",
            "-S",
            "-B",
            "-c",
            "import sys, ssl; from pathlib import Path; "
            "assert Path(sys.prefix).resolve() == Path(sys.exec_prefix).resolve() == Path(sys.argv[1]).resolve() / 'runtime'; "
            "sys.path.insert(0, sys.argv[1] + '/scripts'); "
            "from mobopt.rules import cleanup_rules, protected_packages; "
            "assert cleanup_rules('test') and protected_packages()",
            engine,
        ],
        **common,
        check=True,
    )
    # Exercise the installed engine without a provider, a phone or a system Python.
    for question, action in (
        ("ci sono dei pdf?", "show"),
        ("spostami tutte le foto sulla nas", "prepare"),
    ):
        result = subprocess.run(
            [*command, "assistant", "propose"],
            input=json.dumps({"question": question}).encode(),
            capture_output=True,
            check=True,
            **common,
        )
        answer = json.loads(result.stdout)["data"]
        proposal = answer["proposal"]
        if proposal["action"] != action or answer.get("shared"):
            raise SystemExit("Unexpected offline assistant response")
        if action == "show" and proposal["criteria"].get("extensions") != ["pdf"]:
            raise SystemExit("Missing PDF filter")
        if action == "prepare" and (
            proposal.get("operation") != "move"
            or proposal["criteria"].get("category") != "photo"
            or proposal.get("destination_alias", "").casefold() != "nas"
        ):
            raise SystemExit("Missing photo scope or NAS destination")
    print("Offline PDF search and NAS preparation passed.")
    expect("missing_adb", "doctor")
    expect("confirmation_required", "setup", "adb")
    if (state / "platform-tools").exists():
        raise SystemExit("Unexpected installation before confirmation")
    adb = state / "platform-tools/adb"
    adb.parent.mkdir(parents=True)
    adb.write_text(
        '#!/bin/sh\ncase "$1" in\n'
        'version) echo "Android Debug Bridge version 1.0.41" ;;\n'
        'devices) echo "List of devices attached"; printf "EXAMPLE\\tunauthorized\\n"; '
        ': > "$HOME/checked" ;;\n*) exit 1 ;;\nesac\n'
    )
    adb.chmod(0o700)
    expect("unauthorized", "doctor")
    marker = root / "checked"
    marker.unlink()
    # Only the actual webview invoking the native bridge can recreate this marker.
    with subprocess.Popen(
        [app / "Contents/MacOS/mobile-optimizer"], cwd=root, env=env
    ) as gui:
        try:
            for _ in range(150):
                if marker.exists():
                    print("Relocated app reached the simulated ADB through the bridge.")
                    return
                if gui.poll() is not None:
                    break
                time.sleep(0.1)
            raise SystemExit("App did not complete the simulated connection check")
        finally:
            gui.terminate()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="Mobile Optimizer test ") as work:
        smoke(Path(work).resolve())
