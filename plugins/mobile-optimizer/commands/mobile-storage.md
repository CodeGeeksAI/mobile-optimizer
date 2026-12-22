---
description: "Report where the phone's storage went: totals, space by kind, heaviest folders, largest files."
argument-hint: '[how many largest files to list, default 20] [phone folder to scan, default /sdcard/]'
allowed-tools: Bash, Read
---

Report where the storage of the phone went. Input: `$ARGUMENTS` (optional: the number of largest files to list, and a phone folder to scan).

Before anything else, read the [[mobile-optimizer]] skill and follow its rules: reply in the user's language, change the phone only through the tool, and only after the user approved what a dry run showed.

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" storage --top 20
```

Choose a shared folder with `--root`, for example `--root "/sdcard/DCIM/"`
or a folder under `/storage/`. Use a nonnegative integer for `--top`.
Zero hides the largest files while keeping the totals. A full scan can take
a minute. The folder limits the file measurements only. Device capacity
and cached Android estimates still describe the phone.

Identify the measurement time and scope. Android estimates by kind can
be older than the file scan. Never add those figures together. Distinguish
unavailable data from zero and partial coverage from a complete scan.

Show the user every table of the report, complete and in the order printed: overview, space by kind, files by type, heaviest folders, largest files, scan coverage. Keep paths and sizes exactly as printed. Then add a short reading of the numbers: which kind and which two or three folders hold most of the space, and which command fits each finding:

- photos and videos fill the space: /mobile-offload moves them to the computer after verifying each copy;
- caches, installers, temporary files: /mobile-cleanup;
- apps and their data: /mobile-apps.

This command changes nothing on the phone. Do not delete anything from here, even if the user asks: start the matching command, which plans first.

## Questions about space

In Claude Code and Codex, explain the report in the current conversation.
Do not start a second paid request to another assistant. If the owner uses
the desktop goal field, the app requests a separate explanation only after
the owner chooses the provider and billing method and submits a question.
Keep the measurement time and any coverage limits visible. Never include a
phone serial, file list, path or thumbnail in a provider summary. Never ask
the owner to paste tokens or API keys into the conversation.

## Local suggestions

For suggested groups use `--serial "<serial>" --json storage --suggestions`.
Report each group’s count, occupied bytes, measurement time and coverage.
The shared rules find confirmed screenshots and videos of at least 100 MiB.
These files may be valuable. Offer to show the matching criteria with
/mobile-files. Do not select files or assume that occupied space is recoverable.

## Dated local reports

Use `--serial "<serial>" storage --save` to measure and save a report.
For a previous reading, use `--serial "<serial>" storage --saved` instead
of running a new scan. No USB connection is needed. Verify the selected
profile, state the original time, folder, coverage and ranking limit, and
label the numbers as historical. Never infer the limit from the row count.
If there is no report, explain how to save the first one.
