# 21. Reopen dated reports without USB

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 43](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can reopen a disconnected profile to inspect the last measurements, review
past changes and edit local preferences.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

The work composes persisted reports and existing profile history with an explicit
stale-data state.

## Acceptance criteria

- [ ] Persist readable report snapshots on the computer with device identity,
      measurement time and coverage. Show a disconnected state, last scan date and
      sensible first-scan guidance when empty.
- [ ] Allow report and activity review and preference edits without the phone. Keep any
      available local recovery independent of USB. Disable fresh scans, phone changes
      and restore to phone until the correct phone is ready.
- [ ] Reconnect a different phone and verify the prior report cannot become its current
      measurement. Refresh the original profile with a fresh report after reconnecting.
- [ ] Exercise restart, no reports, two stored profiles and an unavailable external
      drive. No provider or phone request is required for local browsing.

## Blocked by

- [04 Inspect storage from Overview](04-storage.md)
- [20 Review activity for one phone](20-activity.md)
