---
description: "Find junk on the phone (caches, temporary files, installers, sent-media copies, empty folders) and delete only the groups the user approves."
argument-hint: '[optional group ids to focus on]'
allowed-tools: Bash, Read
---

Find what can be deleted from the phone and delete only what the user approves. Input: `$ARGUMENTS` (optional group ids to focus on).

Before anything else, read the [[mobile-optimizer]] skill and follow its rules: reply in the user's language, change the phone only through the tool, and only after the user approved what a dry run showed.

**Step 1: plan.** This step changes nothing.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" cleanup plan
```

Show the user the whole "What can be deleted" table. Keep the path printed after `Plan file:`; every later step needs it.

**Step 2: let the user choose, group by group.** Ask which groups to delete. For each group say in one sentence what it is, how much it frees, and that deleted files cannot be recovered. If the user wants to see what is inside a group, show it:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" cleanup show --plan <plan file> --group <group id> --limit 50
```

Raise `--limit` when the user asks for more. Deleting single files of a group is not supported: a group is deleted whole or left alone.

**Step 3: groups that hold media.** A group with "Holds media: yes" contains photos, videos or audio that may exist nowhere else. Say so plainly, and suggest /mobile-offload first when the files look like the user's own. Add `--allow-media` only when the user, after that warning, explicitly asks to delete that group.

**Step 4: apply.** Only for the groups the user approved, with one `--group` per group:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" cleanup apply --plan <plan file> --group <group id> --confirm
```

Without `--confirm` the same command is a dry run; use it whenever the user wants to see once more what would happen. Never add `--confirm` for a group the user did not approve in this conversation.

**Step 5: report.** Show the "Result" table. If "Still there" is not zero, say how many items the phone refused to delete. Make a new plan before any further deletion: a plan describes the phone at the time it was made.
