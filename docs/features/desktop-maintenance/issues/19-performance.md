# 19. Inspect memory and CPU in Diagnostics

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#performance-and-health) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can investigate a slow phone using measured information and inspect the busiest processes on demand.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

CPU percentages use different denominators and samples may be incomplete or incomparable.

## Acceptance criteria

- [x] Open Performance within Diagnostics. Show available and total RAM, swap, overall CPU, load, temperature, animation scales and ranked process lists for memory and CPU, with an editable top count initially five.
- [x] Use compact comparisons and plain-language findings with technical details. Distinguish overall capacity from 100 percent of one core. Identify the two-second sample and offer a repeat before interpreting a spike.
- [x] Use the same readings for a local slowness question and a manual report. Handle missing temperature, a malformed CPU sample and a failed process list without inventing zero or a cause.
- [x] Test against captured fictional readings. Keep detailed process checks on demand and process names local. No automatic changes or performance promises.

## Verification

- 33 focused Python tests passed on fictional data. The manual report and
  local slowness question agree on available memory, storage, temperature and
  overall CPU. Invalid samples and failed process reads preserve independent
  measurements. The plugin guide uses `--redact-processes` for anonymous ranks.
- The Rust `actual_plugin_through_native_bridge` test passed with simulated
  ADB, checking the selected phone, requested count and both CPU denominators.
- TypeScript and eight Health and Performance desktop tests passed. They cover
  English and Italian, light and dark themes, keyboard measurement, repeat,
  missing values and late replies after a workspace switch.
- Headless Chrome rendered a synthetic reading with a long process name
  and unavailable temperature at 900 × 600 in both languages and themes.
  There were no page errors or horizontal overflows.
- Physical-device checks remain in ticket 31.

## Blocked by

- [18 Show a lightweight phone summary and Health report](18-health.md)
