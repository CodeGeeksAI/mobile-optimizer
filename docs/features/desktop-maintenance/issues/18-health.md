# 18. Show a lightweight phone summary and Health report

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#automatic-readings-and-deliberate-analysis) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

The owner sees useful readings in Overview and opens Health for explanations without running expensive checks on connection.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The challenge is keeping missing measurements, refresh cadence and phone identity consistent while excluding deferred checks.

## Acceptance criteria

- [x] Add Diagnostics with Health and link the compact Overview indicators to details. Show charge separately from controller condition, temperature, free space, available RAM, uptime and patch date and age.
- [x] Collect lightweight indicators automatically at appropriate intervals independently of frequent connection polling. Avoid app inventories, detailed process checks, full storage scans and AI on connection.
- [x] Keep missing readings unavailable, including absent temperature. Show time, status and a plain-language next step without a composite score. Keep the existing CLI health workflow available and defer the agreed security indicators.
- [x] Test missing and stale readings, threshold boundaries, disconnect and a phone switch. Verify that old replies cannot update the new phone and drill-down requires no provider.

## Verification

- `health --summary` runs six lightweight shell reads. The full `health`
  command retains its additional checks. Twelve Python health and Doctor
  tests passed, including missing capacity, absent temperature, true zero
  and threshold boundaries.
- The Rust `actual_plugin_through_native_bridge` test passed using simulated
  ADB, including rejection of another phone's report.
- TypeScript and 32 desktop tests passed across Health, Overview, Activity,
  Storage and operator mode. Coverage includes English and Italian, light
  and dark themes, keyboard drill-down without a provider, late replies
  after switching or disconnecting, and recovery after stale or failed
  reads. The desktop samples on connection and one minute after each
  response. Readings expire after 90 seconds and stay out of history.
- Headless Chrome rendered the mocked Summary and Health views at
  900 × 600 in both languages and themes without horizontal overflow.
- Tests used fictional phones. Physical-device checks remain in ticket 31.

## Blocked by

- [09 Show useful device details in Overview](09-device-details.md)
