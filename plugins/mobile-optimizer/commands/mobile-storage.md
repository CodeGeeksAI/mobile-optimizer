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

Use `--top <n>` for another number of files and `--root <phone folder>` to scan one folder, for example `--root /sdcard/DCIM/`. The scan of a full phone can take a minute.

Show the user every table of the report, complete and in the order printed: overview, space by kind, files by type, heaviest folders, largest files. Keep paths and sizes exactly as printed. Then add a short reading of the numbers: which kind and which two or three folders hold most of the space, and which command fits each finding:

- photos and videos fill the space: /mobile-offload moves them to the computer after verifying each copy;
- caches, installers, temporary files: /mobile-cleanup;
- apps and their data: /mobile-apps.

This command changes nothing on the phone. Do not delete anything from here, even if the user asks: start the matching command, which plans first.
