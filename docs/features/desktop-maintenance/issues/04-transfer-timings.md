# 04. Explain transfer time in Activity

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../transfer-performance.md#progress-and-timings) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can expand a transfer to see where time was spent without exposing private paths in timing data.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Accurate totals require distinguishing overlapping I/O, restarts and user waiting across multiple journal entries.

## Acceptance criteria

- [ ] Measure active intervals locally. Separate preview and confirmed work, exclude approval waits and paused time, and record only phases that ran.
- [ ] Measure checks, search, transfer, synchronization, verification, publication and removal where available. Treat a direct ADB pull to the NAS as one combined interval unless separate measurements exist.
- [ ] Expose durations in structured plugin results and one Activity summary per transfer. Use aligned values and short bars on a common scale. Preserve file outcomes and label missing historical timings unavailable.
- [ ] Use a controlled clock to test a long confirmation delay, skipped search, failure, pause and retry. Never double-count completed work or add personal names, paths or device identifiers to timing records.

## Blocked by

- [03 Show the active transfer phase immediately](03-transfer-progress.md)
