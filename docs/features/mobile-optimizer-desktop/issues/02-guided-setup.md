# 02. Guide first connection without a terminal

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 3](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

A new owner can resolve a missing prerequisite or authorization request and reach a
ready Overview without entering a shell command.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

The work adapts existing connection diagnostics to an asynchronous setup flow with
platform-specific failures.

## Acceptance criteria

- [ ] Distinguish a missing ADB executable, no detected phone, pending authorization and
      an offline device through the shared check. Retain the actionable CLI guidance.
- [ ] Use one instruction at a time, checking again after a correction. For an empty
      list offer a data cable and USB debugging checks without claiming a proven cause.
- [ ] Offer guided prerequisite installation through an approved distribution path, with
      consent before making changes and a way to retry after cancellation. Never unlock
      or tap the phone.
- [ ] Simulate each condition through readiness in both languages. Verify that
      cancellation leaves setup recoverable and repeated events do not start parallel
      installations.

## Blocked by

- [01 Open the desktop app and check the phone](01-phone-overview.md)
