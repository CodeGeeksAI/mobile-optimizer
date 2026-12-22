# 23. Compare dated readings in diagnostic History

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#diagnostic-history) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can inspect trends and compare optimization results on a disconnected profile.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Retention, time boundaries and operator isolation must preserve the correct evidence when records are missing.

## Acceptance criteria

- [ ] Persist dated in-depth measurements and available before/after comparisons per phone. Exclude routine polling. Keep customer sessions isolated and do not retain private inventories in aggregate history.
- [ ] Add History to Diagnostics with 7, 30 and 90 days and custom dates. Show free space, temperature, memory, CPU and optimization comparisons with exact readings, gaps and clear units.
- [ ] Make 90-day diagnostic retention adjustable. Test the cutoff and distinguish it from trash, activity, conversation and existing storage report policies. Verify no unrelated record is purged.
- [ ] Test offline reading, an empty range, incomparable samples, clock boundaries and switching customers. Avoid interpolating missing observations or inferring causes. Provide local historical results to both hosts.

## Blocked by

- [19 Inspect memory and CPU in Diagnostics](19-performance.md)
