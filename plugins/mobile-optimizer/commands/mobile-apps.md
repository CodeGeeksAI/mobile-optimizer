---
description: "List apps by size and last use, suggest the ones to remove, and uninstall or reset only the apps the user approves."
argument-hint: '[optional: minimum days since last use, or a package name]'
allowed-tools: Bash, Read
---

Find the apps that take space and are not used, and remove only the ones the user approves. Input: `$ARGUMENTS` (optional: a number of days without use, or a package name).

Before anything else, read the [[mobile-optimizer]] skill and follow its rules: reply in the user's language, change the phone only through the tool, and only after the user approved what a dry run showed.

**Step 1: list.** This step changes nothing.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" apps list --unused-days 60
```

Use `--unused-days 0` for every app. Show the three tables: apps the user installed, preinstalled apps that can be removed from the profile, and preinstalled apps holding the most data. Add the common name next to a package name when you are sure of it; never guess.

**Step 2: suggest.** Point out apps that are large and idle for a long time, and say why for each. An app marked "Removal tested: no" comes from a community-known list and was not tested by this project: say so. Leave the choice to the user.

**Step 3: apply, one app at a time, after the user approved that app.** Run the command without `--confirm` first and read its notes to the user: they state what is lost and whether an undo exists.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" apps uninstall <package> --confirm
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" apps clear-data <package> --confirm
```

- `uninstall` on an app the user installed deletes the app and its data. It cannot be undone.
- `uninstall` on a preinstalled app removes it from the user's profile only; the report prints the command that brings it back.
- `clear-data` resets an app to its just-installed state: accounts, settings and offline content inside it are deleted. It cannot be undone.

The tool refuses packages the phone needs (system interface, phone, keyboard and home screen in use, Google services). Do not work around a refusal with other commands; tell the user why it was refused.

**Step 4: report** what was removed and the undo command of each reversible change.
