# 23. Compare dated readings in diagnostic History

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#diagnostic-history) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can inspect trends and compare optimization results on a disconnected profile.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Retention, time boundaries and operator isolation must preserve the correct evidence when records are missing.

## Acceptance criteria

- [x] Persist dated in-depth measurements and available before/after comparisons per phone. Exclude routine polling. Keep customer sessions isolated and do not retain private inventories in aggregate history.
- [x] Add History to Diagnostics with 7, 30 and 90 days and custom dates. Show free space, temperature, memory, CPU and optimization comparisons with exact readings, gaps and clear units.
- [x] Make 90-day diagnostic retention adjustable. Test the cutoff and distinguish it from trash, activity, conversation and existing storage report policies. Verify no unrelated record is purged.
- [x] Test offline reading, an empty range, incomparable samples, clock boundaries and switching customers. Avoid interpolating missing observations or inferring causes. Provide local historical results to both hosts.

## Verification

- 54 focused Python tests passed on synthetic inputs. Coverage includes
  explicit reports, skipped polling, exact UTC expiry, local midnight,
  clock rollback, incomplete and incomparable pairs, independent policies,
  failed saves and two customers using the same phone.
- The Rust diagnostic contract test and `actual_plugin_through_native_bridge`
  passed. The latter reopens the aggregate comparisons with simulated ADB
  disconnected. Both plugin hosts use the `diagnostics` command documented
  in `mobile-performance`.
- TypeScript and 11 desktop tests passed, including profile selection
  offline, keyboard input, both languages and themes, empty dates,
  stale responses and explicit retention changes.
- Retention applies on reads and writes for the selected profile. The
  default is 90 elapsed days. Date filters use inclusive local days.
  Live hardware checks remain in ticket 31.

## Blocked by

- [19 Inspect memory and CPU in Diagnostics](19-performance.md)
