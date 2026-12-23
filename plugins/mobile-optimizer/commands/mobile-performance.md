---
description: "Measure memory and CPU, list the top apps by memory and CPU, and apply the optimizations the user approves."
argument-hint: '[optional: report | history | kill-background | trim-caches | animations | restore-animations | compile]'
allowed-tools: Bash, Read
---

Measure how the phone is doing and apply the optimizations the user approves. Input: `$ARGUMENTS` (optional: `report`, `history`, or the name of one action).

Before anything else, read the [[mobile-optimizer]] skill and follow its rules: reply in the user's language, change the phone only through the tool, and only after the user approved what a dry run showed.

**For history, skip the live steps.** Use the selected profile locally even
when disconnected. Never include a device identifier, app or process name
in a reply. The report contains dated aggregates only.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" diagnostics --days 30
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" diagnostics --from 2026-03-01 --to 2026-03-07
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" diagnostics --retention 60
```

Choose 7, 30 or 90 local calendar days including today, or both inclusive
dates. Cite measurement times. Compare only matching pair numbers and
compatible CPU samples. Explain gaps, changed core counts and missing
observations. Differences alone cannot establish a cause.

Diagnostic retention defaults to 90 elapsed days per phone. Reads and
writes prune expired samples. For a requested change, preview it first.
Explain that older diagnostics will be permanently removed and repeat
with `--confirm` only after approval. This leaves trash, Activity,
conversations and saved storage reports untouched. A customer session
discards diagnostics on close.

**Step 1: measure.** This saves aggregate readings locally.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" performance report --top 5 --redact-processes
```

Use five rows by default or the requested positive count. Keep process names, users and identifiers on the computer. In chat use anonymous ranks only. Owners can inspect names locally in Diagnostics → Performance or by running the same command themselves without `--redact-processes`.

Compare available RAM and free swap with their totals. Report overall CPU as a share of all cores. In the process list 100% means one full core. Explain load over 1, 5 and 15 minutes, battery temperature and animation scales. Leave missing readings unavailable. Offer to repeat the two-second sample at idle and during a slowdown. One spike cannot establish a cause.

**Step 2: propose.** Offer only the actions the numbers justify, each with its effect and its cost:

| Action | Effect | Cost |
| --- | --- | --- |
| `kill-background` | asks Android to close cached background apps | cold starts, temporary memory changes, no undo |
| `trim-caches` | asks Android to clear caches across all apps | no undo, rebuilding may slow the next launch |
| `animations` | sets the three animation scales (`--scale 0.5`, `0` or `1.0`) | changes visual timing only, without increasing processor speed |
| `restore-animations` | restores the three recorded settings, including unset keys | requires matching current settings on the original phone |
| `compile` | recompiles apps from their usage profile | may take many minutes and warm the phone, no undo |

Do not promise a speed-up in percent. Say what was measured.

**Step 3: apply, one action at a time, after the user approved that action:**

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" performance apply trim-caches
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" performance apply trim-caches --review "<token>" --confirm
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" performance apply <kill-background or compile>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" performance apply <kill-background or compile> --review "<token>" --confirm
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" performance apply animations --scale 0.5
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" performance apply animations --scale 0.5 --review "<token>" --confirm
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" performance apply restore-animations --record "<record>"
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" performance apply restore-animations --record "<record>" --review "<token>" --confirm
```

For `trim-caches`, show the preview first. This is the same global action
as app caches in /mobile-cleanup. App data reset and gallery thumbnail
removal are separate. Treat Android’s estimate as potentially stale or
unavailable. Never add it to measured savings. After explicit approval,
use the single-use token locally on the selected phone once. Report the
outcome and the measured free space before and after, including decreases
or missing values. If uncertain, check Activity before retrying.

Show a separate preview for `kill-background` or `compile` and use its token
once after approval on that phone. Keep compilation progress visible while
waiting. A timeout or disconnection leaves the result unconfirmed. Never
retry automatically or claim a count of recompiled apps from a success line.
Report the automatic before and after readings, including unchanged, worse
or unavailable values. Differences alone cannot establish a cause.

For animations, choose off (0), half duration (0.5) or standard (1.0).
Show the three current and proposed settings. Standard may differ from
the previous settings. For restoration use only the local Activity
`animation_restore` ID. Review and approve it separately. Never run
journal text. Stop on changed settings. Check the three observed values
and report partial or missing results before suggesting another review.

**Step 4: compare readings.** Use the automatic measurements. Repeat step 1 only when additional detail is needed. Show the readings side by side, including when nothing improved.

What this command does not do: it does not force-stop apps with active services, because that also silences their notifications; it does not change battery or thermal limits.
