---
description: "Check the connection or, on request, analyze storage, cleanup, apps, health and performance."
argument-hint: '[analyze] [optional device serial]'
allowed-tools: Bash, Read
---

Check the connection between this computer and the phone. Input: `$ARGUMENTS` (optional `analyze` and device serial).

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

For a ready phone, use `data.phone` for manufacturer, API level, Android
patch date and ADB version when requested. Keep unavailable fields unknown.

Read the report and tell the user, in order:

1. Whether adb was found. If the tool prints `error: adb not found on PATH`, read `${CLAUDE_PLUGIN_ROOT}/skills/mobile-optimizer/setup.md` and walk the user through the install steps for their operating system. Do not install anything without asking.
2. The state of each attached device and what to do about it (the report's "What to do" column). For `unauthorized`, or when no device is listed, walk the user through the "Turn on USB debugging" steps of the same setup file, one step at a time, then run `doctor` again.
3. When the phone is ready: model, Android version, security patch, battery, total and free storage, and the commands that make sense next: /mobile-storage, /mobile-cleanup, /mobile-performance, /mobile-apps, /mobile-offload, /mobile-health.

This command changes nothing on the phone.

## Analyze phone

Only on an explicit request for a full analysis, after checking the active
phone, run this local read-only command once. No AI account is needed to
run it directly.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py" --serial "<serial>" --json analyze
```

Lead with up to three entries of `data.findings` in engine order. Use the
Priorities table for the reason, next step and linked report. Offer all
findings on request, preserving the four priority labels. Keep estimates
distinct from measured space. App and cache sizes can be stale. Count
app caches once, even if Performance also offers trimming. Unknown usage
and a single CPU sample cannot establish inactivity or a cause of slowness.

Use the aggregate `data.checks` for health, storage, cleanup, apps and
performance. Keep missing readings, failed checks and incomplete coverage
visible. A denied check does not invalidate completed checks. The desktop
stream is private and must stay outside the assistant conversation.

Reuse `data.checks.cleanup.plan_id` for group inspection and
`data.space_plan_id` for space estimates in /mobile-cleanup. These local
plans belong to this phone and session. Discard the references on a switch.
Opening a result does not select or approve anything. Recheck each target
through its normal review before any approved operation. If another operation
is running, wait for it to finish. Interrupt a running analysis with Ctrl+C.

## Saved phone names

Use `profiles` to list known phones on this computer, including disconnected
ones. A label can describe more than one device. Use the actual serial to
resolve the target. For a requested rename, preview
`--serial "<serial>" profiles --name "<label>"` first and append `--confirm`
only after approval. This changes a label on this computer. It does not
rename the phone itself. To clear a label, preview the same command with
`--name=` and request approval before confirming. The sidebar and Overview
then return to the reported model.
