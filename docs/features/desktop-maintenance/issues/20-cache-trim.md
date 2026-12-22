# 20. Clear app caches once from Cleanup or Performance

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#performance-and-health) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can review the same global cache action from either view and see what actually changed.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The same device operation has two entry points and one estimate that must never be treated as guaranteed savings.

## Acceptance criteria

- [x] Expose one shared action with both entry points. Explain the scope across apps, rebuilding cost and absence of undo. Distinguish cache trimming from app reset and thumbnail cleanup.
- [x] Require a simple explicit confirmation for the reviewed active phone. Journal once, update both views and compare measured space before and after without counting the cached estimate as freed bytes.
- [x] Exercise both routes with an unavailable estimate, no improvement, a refused operation and a switched phone. Verify no double application or data reset.

## Verification

- 17 focused Python tests passed on simulated phones. Both CLI routes use
  the same one-use review. Tests cover unavailable estimates, zero, positive,
  negative and missing changes, refusal, lost connection, replay, changed
  phone and a single journal entry without a data reset.
- The Rust optimization test and `actual_plugin_through_native_bridge`
  passed with simulated ADB. The bridge rejected wrong scope and replay.
- TypeScript and eight desktop tests passed across Cleanup, Performance
  and cache review. English and Italian cases cover cancel, double click,
  switching views mid-operation and dropping a review on phone change.
- Physical-device checks remain in ticket 31.

An integrated Chrome smoke check at 900 × 600 in both languages and themes
opened the shared cache review from Performance with simulated data.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [11 Inspect cleanup groups from Storage](11-cleanup-groups.md)
- [19 Inspect memory and CPU in Diagnostics](19-performance.md)
