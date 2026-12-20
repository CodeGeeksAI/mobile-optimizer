# 17. Manage trash space and retention

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 27](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can inspect trash usage and decide how long recoverable copies remain on
each configured volume.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Retention is a timed destructive operation with ambiguous outcomes when storage is
disconnected.

## Acceptance criteria

- [ ] Display computer volume, availability, used space, recoverable items and expiry
      separately from phone storage. Expose the same policy through the plugin and UI.
- [ ] Default to 30 days and support 7, 15, 30, 60, 90 days or manual-only retention.
      Explain the effect of shortening retention before saving it.
- [ ] Limit expiration to eligible managed trash entries. Show the impact and require
      confirmation for manual emptying. Never treat an unavailable volume as empty or
      purge an unrelated file.
- [ ] Test exact boundaries with a controlled clock, manual-only mode, a disconnected
      disk, a failed purge and an unrelated neighbor. Record outcomes and update
      recovery availability only on verified success.

## Blocked by

- [15 Delete into verified local trash](15-local-trash.md)
