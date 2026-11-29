---
description: "Measure memory and CPU, list the top apps by memory and CPU, and apply the optimizations the user approves."
argument-hint: '[optional: report | kill-background | trim-caches | animations | compile]'
allowed-tools: Bash, Read
---

Measure how the phone is doing and apply the optimizations the user approves. Input: `$ARGUMENTS` (optional: `report`, or the name of one action).

Before anything else, read the [[mobile-optimizer]] skill and follow its rules: reply in the user's language, change the phone only through the tool, and only after the user approved what a dry run showed.

**Step 1: measure.** This step changes nothing.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" performance report --top 5
```

Show every table: memory, top 5 by memory, top 5 by CPU, animation scales, and the notes (CPU now, load average, battery temperature). Explain the numbers briefly: available memory against total, whether swap is nearly full, and whether a process uses a whole core for no visible reason. The CPU table is a two-second sample: when a process looks wrong, run the report a second time before saying so.

**Step 2: propose.** Offer only the actions the numbers justify, each with its effect and its cost:

| Action | Effect | Cost |
| --- | --- | --- |
| `kill-background` | closes cached background apps and frees memory now | those apps start cold next time; Android refills memory over time |
| `trim-caches` | drops every app cache and frees storage | apps rebuild what they need; first start is slower |
| `animations` | sets the three animation scales (`--scale 0.5`, `0` or `1.0`) | none; `1.0` restores the default |
| `compile` | recompiles apps from their usage profile | can take many minutes and warms the phone; useless if Android already did it while charging |

Do not promise a speed-up in percent. Say what was measured.

**Step 3: apply, one action at a time, after the user approved that action:**

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" performance apply <action> --confirm
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" performance apply animations --scale 0.5 --confirm
```

Without `--confirm` the command only describes the action. Run `compile` in the background when the host allows it and tell the user it can take a while.

**Step 4: measure again** with the report of step 1 and show before and after side by side, including when nothing improved.

What this command does not do: it does not force-stop apps with active services, because that also silences their notifications; it does not change battery or thermal limits.
