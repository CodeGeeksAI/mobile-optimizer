---
description: "Check that adb is installed and the phone is connected, authorized and ready."
argument-hint: '[optional device serial]'
allowed-tools: Bash, Read
---

Check the connection between this computer and the phone. Input: `$ARGUMENTS` (an optional device serial; default: the only attached device).

Before anything else, read the [[mobile-optimizer]] skill and follow its rules: reply in the user's language, change the phone only through the tool, and only after the user approved what a dry run showed.

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" doctor
```

With a serial, put `--serial <serial>` before `doctor`.

A successful exit only means a report was produced. Check the connection state
before presenting phone details. With `--json doctor`, use `data.status` and
the serial in the current report. Only `ready` permits a fresh reading. If
several devices are attached, ask which one to use and repeat the check with
its explicit serial. Never reuse an earlier phone's readings.

Read the report and tell the user, in order:

1. Whether adb was found. If the tool prints `error: adb not found on PATH`, read `${CLAUDE_PLUGIN_ROOT}/skills/mobile-optimizer/setup.md` and walk the user through the install steps for their operating system. Do not install anything without asking.
2. The state of each attached device and what to do about it (the report's "What to do" column). For `unauthorized`, or when no device is listed, walk the user through the "Turn on USB debugging" steps of the same setup file, one step at a time, then run `doctor` again.
3. When the phone is ready: model, Android version, security patch, battery, total and free storage, and the commands that make sense next: /mobile-storage, /mobile-cleanup, /mobile-performance, /mobile-apps, /mobile-offload, /mobile-health.

This command changes nothing on the phone.

## Saved phone names

Use `profiles` to list known phones on this computer, including disconnected
ones. A label can describe more than one device. Use the actual serial to
resolve the target. For a requested rename, preview
`--serial "<serial>" profiles --name "<label>"` first and append `--confirm`
only after approval. This changes a label on this computer. It does not
rename the phone itself. To clear a label, preview the same command with
`--name=` and request approval before confirming. The sidebar and Overview
then return to the reported model.
