# 20. Clear app caches once from Cleanup or Performance

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#performance-and-health) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can review the same global cache action from either view and see what actually changed.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The same device operation has two entry points and one estimate that must never be treated as guaranteed savings.

## Acceptance criteria

- [ ] Expose one shared action with both entry points. Explain the scope across apps, rebuilding cost and absence of undo. Distinguish cache trimming from app reset and thumbnail cleanup.
- [ ] Require a simple explicit confirmation for the reviewed active phone. Journal once, update both views and compare measured space before and after without counting the cached estimate as freed bytes.
- [ ] Exercise both routes with an unavailable estimate, no improvement, a refused operation and a switched phone. Verify no double application or data reset.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [11 Inspect cleanup groups from Storage](11-cleanup-groups.md)
- [19 Inspect memory and CPU in Diagnostics](19-performance.md)
