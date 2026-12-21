"""Compare the development app's bundled CLI with the standalone plugin on fake ADB."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from package_macos import APP, ENGINE, PLUGIN, PYTHON

SERIAL = "FAKE123"


def exercise(root: Path, python: Path, engine: Path):
    # A private PATH contains only the fixture and its interpreter. Even if the
    # fixture fails, no host adb, account or real optimizer home is available.
    tools = root / "tools"
    tools.mkdir(parents=True)
    (tools / "adb").symlink_to(PLUGIN / "tests/fixtures/bridge/adb")
    (tools / "python3").symlink_to(sys.executable)
    home = root / "state"
    env = {
        "PATH": str(tools),
        "HOME": str(root),
        "MOBILE_OPTIMIZER_HOME": str(home),
        "FAKE_ADB_STATE": "device",
        "FAKE_SCAN": "transfer",
        "PYTHONDONTWRITEBYTECODE": "1",
    }

    def run(*args, request=None, code=0, **changes):
        result = subprocess.run(
            [
                python,
                "-E",
                "-S",
                "-B",
                engine / "scripts/mobile_optimizer.py",
                "--json",
                "--serial",
                SERIAL,
                *args,
            ],
            cwd=root,
            env={**env, **changes},
            input=json.dumps(request),
            text=True,
            capture_output=True,
            timeout=60,
        )
        assert result.returncode == code, (args, result.stderr)
        if not code:
            return json.loads(result.stdout)["data"]

    assert run("doctor")["status"] == "ready"
    report = run("storage", "--save")
    saved = run("storage", "--saved", FAKE_ADB_STATE="absent")
    assert saved["report"] == report
    answer = run(
        "conversations",
        "ask",
        FAKE_ADB_STATE="absent",
        request={"question": "How much space is free now?"},
    )
    assert answer["measured_at"] == report["measured_at"]
    assert answer["free_bytes"] == report["free_bytes"]
    large = run("files", "scan", FAKE_SCAN="large")
    assert large["count"] == 20000 and large["status"] == "partial" and large["gaps"]
    scan = run("files", "scan")
    assert scan["status"] == "complete"
    selection = run(
        "files",
        "select",
        request=dict(
            serial=SERIAL,
            action="select-matching",
            scan_status=scan["status"],
            files=scan["files"],
        ),
    )
    assert (selection["count"], selection["bytes"]) == (1, 7)
    (item,) = selection["files"]
    assert item["path"] == "/sdcard/DCIM/IMG_20220704.jpg"
    archive = root / "Archive"
    archive.mkdir()
    for mode in ("copy", "move"):
        plan = run(
            "transfer", "plan", "--mode", mode, "--dest", archive, request=selection
        )
        assert plan["status"] == "preview" and plan["items"][0]["id"] == item["id"]
        args = ["transfer", "run", "--mode", mode, "--plan", plan["plan"]]
        assert run(*args)["status"] == "dry_run"
        if mode == "copy":
            paused = run(*args, "--confirm", FAKE_TRANSFER_INTERRUPT="yes")
            assert (
                paused["status"] == "paused"
                and paused["items"][0]["removal"] == "retained"
            )
            args[1] = "resume"
            assert run(*args)["status"] == "dry_run"
            assert not any(path.is_file() for path in archive.rglob("*"))
            assert not run("journal")["entries"]
        result = run(*args, "--confirm")
        assert result["status"] == "complete"
        (transferred,) = result["items"]
        assert transferred["id"] == item["id"]
        assert Path(transferred["target"]).read_bytes() == b"picture"

    # The fixture presents a fresh phone file for this separate trash scenario.
    plan = run("delete", "plan", request=selection)
    assert plan["mode"] == "trash" and plan["items"][0]["id"] == item["id"]
    delete = ["delete", "run", "--plan", plan["plan"]]
    assert run(*delete)["status"] == "dry_run"
    run(*delete, "--confirm", code=2)
    assert len(run("journal")["entries"]) == 2
    deleted = run(*delete, "--confirm", "--allow-media")
    assert deleted["removed"] == 1
    record = deleted["items"][0]["record"]
    recovered = root / "Recovered"
    recovered.mkdir()
    for action, target, settings in [
        ("recover", recovered / Path(item["path"]).name, {"FAKE_ADB_STATE": "absent"}),
        ("restore", home / "simulated-restore.jpg", {"FAKE_SCAN": "restore"}),
    ]:
        command = ["trash", action, "--record", record]
        if action == "recover":
            command.extend(["--dest", recovered])
        preview = run(*command, **settings)
        assert preview["status"] == "preview" and preview["path"] == item["path"]
        run(*command, "--confirm", code=2, **settings)
        assert not target.exists()
        approval = ["--confirm", "--review", preview["review"]]
        assert run(*command, *approval, **settings)["status"] == "complete"
        assert target.read_bytes() == b"picture"
        run(*command, *approval, code=2, **settings)

    journal = run("journal", FAKE_ADB_STATE="absent")
    assert journal["summary"]["records"] == journal["summary"]["complete"] == 5
    outcomes = {r["action"]: (r["outcome"], r["removal"]) for r in journal["entries"]}
    assert outcomes == {
        "copy": ("copied", "retained"),
        "move": ("archived", "removed"),
        "trash": ("trashed", "removed"),
        "recover": ("recovered", None),
        "restore": ("restored", None),
    }, outcomes
    assert next(r for r in journal["entries"] if r["action"] == "trash")["recovery"]
    return selection, large["gaps"], [row["id"] for row in large["files"]], outcomes


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization so that checks are enabled.")
    with tempfile.TemporaryDirectory(prefix="Engine comparison ") as tmp:
        work = Path(tmp).resolve()
        standalone = work / "Standalone plugin"
        shutil.copytree(
            PLUGIN,
            standalone,
            ignore=shutil.ignore_patterns("tests", "__pycache__", ".ruff_cache"),
        )
        reference = exercise(work / "plugin", Path(sys.executable), standalone)
        actual = exercise(work / "app", APP / ENGINE / PYTHON, APP / ENGINE)
        assert actual == reference
        print(
            "Matched scan identities and gaps, selection, approvals, bytes and journal outcomes."
        )
