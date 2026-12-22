# 31. Verify the packaged app, Android and NAS

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#acceptance-scenarios) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

A release reviewer can distinguish verified behavior on a real Mac and phone from simulated results and unmet prerequisites.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Interpreting physical evidence across USB, network storage and two hosts requires careful control of scope and timing.

## Acceptance criteria

- [ ] Use a matching packaged Mac app, installed Codex and Claude Code hosts, authorized Android hardware and a mounted test share. Record versions and redacted pass, fail or blocked evidence. Use only explicitly authorized disposable test data and actions.
- [ ] Compare small copies to a deep archive and a small folder with search off and on. Record preview, first visible phase, active times and outcomes separately from user wait. Verify hashes, collisions, retained originals, move and safe resume.
- [ ] Check phone analysis, relevant warnings, plan exclusions, scoped recovery, diagnostic history and Activity. Demonstrate both languages and themes. Record unavailable or unauthorized app changes and device checks as unverified.
- [ ] Confirm operator isolation across customers and restarts. Keep simulated substitutions separate from physical evidence. Do not publish, make unapproved changes or claim readiness from automated checks alone.

## Blocked by

- [30 Verify end-to-end parity and visual usability](30-parity.md)
