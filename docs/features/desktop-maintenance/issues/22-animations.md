# 22. Change and restore animation speed

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#activity-and-recovery) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can choose an animation speed and restore the exact previous settings from Activity.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Three independent settings may differ initially and later changes can invalidate a restore.

## Acceptance criteria

- [x] Offer off, half and standard duration with the exact values 0, 0.5 and 1.0 in details. Explain the visual effect without promising a faster processor.
- [x] Preview and confirm one change on the active phone. Preserve the three prior values as structured data and check the actual values after applying. Record partial outcomes honestly.
- [x] Offer a new, explicit restore review scoped to the recorded change. Recheck the phone and current values. Never run journal text or silently overwrite an intervening edit.
- [x] Test unequal starting values, unsupported scales, refusal, an external change and a second phone. Compare before and after and show the restoration result in Activity.

## Verification

- 86 focused Python tests passed on simulated phones. The animation cases
  include unequal scales, unset settings, unsupported input, refusal,
  partial completion, disconnect, an edited journal, another phone and
  intervening changes before and during restoration.
- Two Rust optimization tests and the native bridge integration passed.
  The latter changed all three scales through simulated ADB, selected
  the Activity record and restored the original values including an absent key.
- TypeScript and 21 focused desktop tests passed. English and Italian
  reviews share the same scale choices and explicit confirmation. Activity
  shows recorded values and refuses stale restoration previews.
- Real-device acceptance remains separate in ticket 31.

An integrated 900 × 600 Chrome check covered both animation reviews with
different prior settings and one unset value, in both languages and themes
using simulated data.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [19 Inspect memory and CPU in Diagnostics](19-performance.md)
