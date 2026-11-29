---
description: "Move photos and videos from the phone to a folder on this computer or NAS, verifying every copy by SHA-256 before deleting it from the phone."
argument-hint: '<destination folder> [image|video|all] [before YEAR] [minimum size in MB]'
allowed-tools: Bash, Read
---

Move photos and videos from the phone to a folder on this computer, and delete each one from the phone only after a verified copy exists. Input: `$ARGUMENTS` (destination folder, then optional filters).

Before anything else, read the [[mobile-optimizer]] skill and follow its rules: reply in the user's language, change the phone only through the tool, and only after the user approved what a dry run showed.

The destination is any folder this computer can write to: a local disk, an external drive, or a mounted network share. If the user gave none, ask for it. Files land in `<destination>/<year>/<month>/`, the date taken from the file name or, failing that, from the modification time.

**Step 1: plan.** This step changes nothing.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" offload plan --dest <destination folder>
```

Filters: `--kind image|video|all`, `--before-year <year>` (only files dated before that year), `--min-size-mb <n>`, and `--root <phone folder>` (repeatable) to scan other folders than the camera, pictures and movies folders. Media received through chat apps is outside the default folders and stays on the phone unless the user names its folder.

Show the per-year table and the total. Keep the path printed after `Plan file:`.

**Step 2: confirm.** Tell the user what will happen: every file is hashed on the phone; a file with the same SHA-256 already in the destination, even under another name, counts as archived; otherwise the file is copied and the copy is hashed; only then is the file deleted from the phone. Ask whether to delete after copying or to copy only (`--keep-on-phone`).

**Step 3: run**, after the user approved:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" offload run --plan <plan file> --confirm
```

Large libraries take long, mostly because of the copy speed. Run it in the background when the host allows it; progress is printed one line per file.

**Step 4: report.** Show the "Outcome" table and explain each outcome present:

- `ALREADY-ARCHIVED`: an identical copy was already in the destination; nothing was copied.
- `COPIED`: copied and verified.
- `KEPT-NAME-TAKEN`: a different file with the same name is in the destination folder; the phone file was kept. Ask the user how to resolve it; never overwrite.
- `KEPT-COPY-DIFFERS`: the copy did not match and was discarded; the phone file was kept. Run again later.
- `MISSING-ON-PHONE`: the file was gone before the run reached it.
- anything ending in `-DELETE-FAILED`: the copy is verified but the phone refused the deletion.

Give the path of the per-file report. Never delete a kept file by other means.
