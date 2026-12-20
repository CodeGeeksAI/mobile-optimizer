# 19. Restore to the original phone

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 29](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can restore an approved trash entry to its original location on the
original phone.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

This introduces the only new device file-write exception and must constrain both the
input and destination.

## Acceptance criteria

- [ ] Expose a dedicated restore preview bound to one managed recovery record, its
      source phone and original shared-storage path. Limit writes to an approved
      restoration. No general upload command.
- [ ] Reject a different phone, an unsafe path, a changed source or a conflicting
      replacement at the destination. Require confirmation, verify the restored bytes
      and retain the recoverable copy on failure.
- [ ] Journal the result and explain the computer recovery alternative. Test
      cancellation, unplug, tampered records, collisions, successful round trip and
      read-only browsing with the simulated phone.
- [ ] Flag the narrow write-invariant exception in the implementing PR title. Update the
      agent contract, both guides and the invariant tests in the same change.

## Blocked by

- [18 Recover a file without the phone](18-recover-computer.md)
