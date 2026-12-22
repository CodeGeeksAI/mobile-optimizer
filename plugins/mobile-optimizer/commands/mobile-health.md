---
description: "Check the phone for signs of tampering, missing security updates, risky settings and battery wear. Read-only."
argument-hint: '[optional device serial] [--summary]'
allowed-tools: Bash, Read
---

Check the phone for signs that it is tampered with, outdated or worn. Input: `$ARGUMENTS` (an optional device serial and `--summary`).

Before anything else, read the [[mobile-optimizer]] skill and follow its rules: reply in the user's language, change the phone only through the tool, and only after the user approved what a dry run showed.

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" health
```

For a quick Health summary, append `--summary`. This reads charge, battery
controller condition, temperature, free space, available RAM, uptime and
patch age. It skips security checks, app inventories and process lists.
Give the measurement time and a next step for each warning. Treat unavailable
readings as gaps and avoid an overall score.

Show the whole "Checks" table. Then explain, in plain words, every row whose status is `warning` or `info`: what it means, why it matters, and where in the phone's settings the user can act on it. For accessibility services and apps installed outside a store, list each entry and ask the user whether they recognize it; do not call an app malicious on this evidence alone.

Say clearly what this check is: a set of quick indicators. It is not a malware scan and not a forensic analysis. A clean table does not prove the phone is clean.

This command changes nothing on the phone. To remove an app found here, use /mobile-apps.
