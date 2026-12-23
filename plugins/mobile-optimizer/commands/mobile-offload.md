---
description: "Move photos and videos from the phone to a folder on this computer or NAS, verifying every copy by SHA-256 before deleting it from the phone."
argument-hint: '<destination folder> [image|video|all] [before YEAR] [minimum size in MB]'
allowed-tools: Bash, Read
---

Move photos and videos from the phone to a folder on this computer, and delete each one from the phone only after a verified copy exists. Input: `$ARGUMENTS` (destination folder, then optional filters).

Before anything else, read the [[mobile-optimizer]] skill and follow its rules: reply in the user's language, change the phone only through the tool, and only after the user approved what a dry run showed.

To compare years before choosing a destination or prepare an interruptible
transfer from an existing scan, follow **Archive by year** in /mobile-files.
Both workflows use the same media, year and size rules.

The destination is any folder this computer can write to: a local disk, an external drive, or a mounted network share. If the user gave none, ask for it. The initial layout is `<destination>/<year>/<month>/`, using the date in the file name or the modification time as a fallback.

Use the saved layout for this phone and folder, or the personal default. For a one-time
change add `--layout year-month`, `--layout original` (shared storage tree)
or `--layout flat` (all files in the chosen folder) to the plan. Follow
/mobile-files for a saved change. Rebuild and review after any edit.

**Step 1: plan.** This step changes nothing.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" offload plan --dest <destination folder>
```

Filters: `--kind image|video|all`, `--before-year <year>` (only files dated before that year), `--min-size-mb <n>`, and `--root <phone folder>` (repeatable) to scan other folders than the camera, pictures and movies folders. Media received through chat apps is outside the default folders and stays on the phone unless the user names its folder.

Show the annual totals, skipped files and search choice. Explain any
incomplete source folders in `data.gaps`. Offer another scan or a review
of only the accessible subset. Keep the path printed
after `Plan file:`. The plan records source hashes and the destination volume.
Changing the search setting affects future plans. If a plan predates these
checks, make a fresh plan and show it before asking for approval.

**Step 2. Confirm the plan.** The tool checks the planned target first. An identical
SHA-256 copy there can be reused in personal mode. A different file blocks that target.
Only plans with recursive duplicate search enabled can reuse verified copies
elsewhere in the destination. The shared setting starts off. Follow the
/mobile-files duplicate search instructions only for an explicit change.
Explain that new copies are also verified before removal. Ask whether to
delete after copying or keep originals (`--keep-on-phone`).

**Step 3: run**, after the user approved:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" offload run --plan <plan file> --confirm
```

Add `--keep-on-phone` when the user chose to keep originals. Large libraries
can take time to hash and copy. Run in the background when the host allows
it. The tool announces each phase before starting it and reports each
file outcome. For structured progress use `--json` before `offload` and
`--phases` after `plan` or `run`. Read one event per line on stderr.
A `phase` does not count as a finished file. Wait for the `outcome` event
and use stdout for the final report.

The JSON result includes `data.timings` even without live updates.
`preview_us` and `execution_us` give active microseconds by phase.
`copy` includes the destination write. Each confirmed Offload run has
its own timing summary in the scoped journal.

**Step 4: report.** Show the "Outcome" table and explain each outcome present:

- `ALREADY-ARCHIVED`: an identical copy was already in the destination; nothing was copied.
- `COPIED`: copied and verified.
- `KEPT-NAME-TAKEN` means the target conflicts with another file or a selected name. Review the destination. Never overwrite.
- `KEPT-COPY-DIFFERS` or `KEPT-UNVERIFIED` means verification failed. Check the original and the archive before retrying.
- `KEPT-SOURCE-CHANGED` means the phone file changed. Prepare a new plan.
- `KEPT-NO-SPACE` means the copy did not fit. Choose a destination with more free space.
- `MISSING-ON-PHONE`: the file was gone before the run reached it.
- anything ending in `-DELETE-FAILED`: the copy is verified but the phone refused the deletion.

Give the path of the per-file report, which records actual verified locations. Never delete a kept file by other means.
