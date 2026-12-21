# 20. Isolate and clear operator sessions

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 21, 36, 39](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An operator ends a customer session and can safely connect another phone without
carrying private information forward.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Privacy cleanup must handle crashes and recovery without destroying retained
originals.

## Acceptance criteria

- [ ] Provide optional operator mode and an obvious End session action. Isolate active
      state before another customer can browse, even when the phone model is identical
      or the same phone returns.
- [ ] Purge customer conversations, temporary rules, previews, cached results and
      selections on end or customer switch. Test interrupted shutdown and cleanup on
      restart before showing another session.
- [ ] Protect required journal, interrupted operations and managed trash from later
      clients. Keep delivered files and existing personal histories intact. Never resume
      under another customer's identity.
- [ ] Allow only deliberate professional settings across sessions. Verify no private
      context, suggestions, search history or prior authorization appears in the next
      session.

## Blocked by

- [13 Revisit bounded per-phone history](13-memory.md)
