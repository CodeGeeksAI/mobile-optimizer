# 18. Show a lightweight phone summary and Health report

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#automatic-readings-and-deliberate-analysis) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

The owner sees useful readings in Overview and opens Health for explanations without running expensive checks on connection.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The challenge is keeping missing measurements, refresh cadence and phone identity consistent while excluding deferred checks.

## Acceptance criteria

- [ ] Add Diagnostics with Health and link the compact Overview indicators to details. Show charge separately from controller condition, temperature, free space, available RAM, uptime and patch date and age.
- [ ] Collect lightweight indicators automatically at appropriate intervals independently of frequent connection polling. Avoid app inventories, detailed process checks, full storage scans and AI on connection.
- [ ] Keep missing readings unavailable, including absent temperature. Show time, status and a plain-language next step without a composite score. Keep the existing CLI health workflow available and defer the agreed security indicators.
- [ ] Test missing and stale readings, threshold boundaries, disconnect and a phone switch. Verify that old replies cannot update the new phone and drill-down requires no provider.

## Blocked by

- [09 Show useful device details in Overview](09-device-details.md)
