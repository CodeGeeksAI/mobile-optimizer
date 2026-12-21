# 17. Resolve named and mounted destinations

**Status:** ready-for-agent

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

- [ ] Register, inspect, rename and forget local, external and mounted network
      destinations explicitly. Keep provider messages free of resolved paths and
      credentials.
- [ ] Resolve a unique alias only. Missing, ambiguous, disconnected or substituted
      destinations require a choice or reconnection. Never fall back to another saved
      folder.
- [ ] Verify mount identity, accessible location, capacity and free space before
      presenting a usable plan and again before execution. Handle unavailable capacity
      honestly.
- [ ] Test duplicate aliases, a different disk at the same path and an unavailable
      share. No built-in SMB login, network discovery or provider call is required.

## Blocked by

None (can start immediately).
