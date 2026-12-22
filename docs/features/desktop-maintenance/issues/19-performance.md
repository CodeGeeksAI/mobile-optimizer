# 19. Inspect memory and CPU in Diagnostics

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#performance-and-health) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can investigate a slow phone using measured information and inspect the busiest processes on demand.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

CPU percentages use different denominators and samples may be incomplete or incomparable.

## Acceptance criteria

- [ ] Open Performance within Diagnostics. Show available and total RAM, swap, overall CPU, load, temperature, animation scales and ranked process lists for memory and CPU, with an editable top count initially five.
- [ ] Use compact comparisons and plain-language findings with technical details. Distinguish overall capacity from 100 percent of one core. Identify the two-second sample and offer a repeat before interpreting a spike.
- [ ] Use the same readings for a local slowness question and a manual report. Handle missing temperature, a malformed CPU sample and a failed process list without inventing zero or a cause.
- [ ] Test against captured fictional readings. Keep detailed process checks on demand and process names local. No automatic changes or performance promises.

## Blocked by

- [18 Show a lightweight phone summary and Health report](18-health.md)
