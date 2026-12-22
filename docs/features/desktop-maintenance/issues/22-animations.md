# 22. Change and restore animation speed

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#activity-and-recovery) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can choose an animation speed and restore the exact previous settings from Activity.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Three independent settings may differ initially and later changes can invalidate a restore.

## Acceptance criteria

- [ ] Offer off, half and standard duration with the exact values 0, 0.5 and 1.0 in details. Explain the visual effect without promising a faster processor.
- [ ] Preview and confirm one change on the active phone. Preserve the three prior values as structured data and check the actual values after applying. Record partial outcomes honestly.
- [ ] Offer a new, explicit restore review scoped to the recorded change. Recheck the phone and current values. Never run journal text or silently overwrite an intervening edit.
- [ ] Test unequal starting values, unsupported scales, refusal, an external change and a second phone. Compare before and after and show the restoration result in Activity.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [19 Inspect memory and CPU in Diagnostics](19-performance.md)
