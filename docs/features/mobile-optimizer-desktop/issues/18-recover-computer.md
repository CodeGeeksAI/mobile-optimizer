# 18. Recover a file without the phone

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 28](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can retrieve a trashed file to a chosen computer folder when the phone is
unavailable.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Recovery has to reconcile a local catalog with removable storage without destroying
the surviving copy.

## Acceptance criteria

- [ ] List available recoverable items for the chosen profile without ADB. Distinguish
      an unavailable volume, expired record and missing or corrupt copy.
- [ ] Let the owner preview and choose a computer destination from either interface. Do
      not overwrite another file. Verify the recovered content and record its actual
      destination.
- [ ] Preserve the recoverable source on cancellation or failure. Keep the history
      available while storage is disconnected and never report a failed recovery as
      successful.
- [ ] Exercise a disconnected phone, a missing disk, a collision and an interrupted
      copy. Compare contents and recovery status after each attempt.

## Blocked by

- [15 Delete into verified local trash](15-local-trash.md)
