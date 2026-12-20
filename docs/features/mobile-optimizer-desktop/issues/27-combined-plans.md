# 27. Review multiple operations without overlap

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 39](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can request several file operations in one sentence, resolve overlaps and
approve each destructive step separately.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Conflicting actions and partial success need exact per-operation authority and
deduplicated totals.

## Acceptance criteria

- [ ] Turn a request to move 2023 photos to a NAS and delete that year's screenshots
      into separate engine plans, with a combined preview and per-operation counts.
- [ ] Identify shared files once, ask only about conflicts and preserve all unaffected
      choices. Recompute the estimate and invalidate affected approvals after a change.
- [ ] Require separate approvals for destructive steps. Declining one operation cannot
      implicitly approve another. Never execute a stale second plan after the first
      changes its inputs.
- [ ] Demonstrate overlapping screenshots, cancellation, a disconnected NAS and partial
      success with a simulated phone. Verify per-file outcomes and the final measured
      storage delta.

## Blocked by

- [16 Confirm permanent deletion explicitly](16-permanent-delete.md)
- [26 Prepare a transfer from a storage goal](26-storage-goals.md)
