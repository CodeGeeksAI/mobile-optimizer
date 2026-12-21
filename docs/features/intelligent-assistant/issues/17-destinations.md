# 17. Resolve named and mounted destinations

**Status:** done

[Specification](../spec.md) · [User stories 21, 33, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can name a chosen mounted destination “NAS” and resolve that name safely in
a transfer review.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

A familiar name must identify the intended volume even after disconnects and
remounts.

## Acceptance criteria

- [x] Register, inspect, rename and forget local, external and mounted network
      destinations explicitly. Keep provider messages free of resolved paths and
      credentials.
- [x] Resolve a unique alias only. Missing, ambiguous, disconnected or substituted
      destinations require a choice or reconnection. Never fall back to another saved
      folder.
- [x] Verify mount identity, accessible location, capacity and free space before
      presenting a usable plan and again before execution. Handle unavailable capacity
      honestly.
- [x] Test duplicate aliases, a different disk at the same path and an unavailable
      share. No built-in SMB login, network discovery or provider call is required.

## Verification

- The transfer command tests cover unavailable storage, a replaced volume at the
  same path, duplicate names, stale registrations, access and capacity failures
  and a full folder containing verified identical copies.
- The Rust bridge tests use a temporary named folder and a simulated phone.
  The desktop tests exercise Settings, selection and the refusal to substitute a
  saved folder. Physical NAS acceptance remains in [ticket 24](24-acceptance.md).

## Blocked by

None (can start immediately).
