# 04. Explain transfer time in Activity

**Status:** done

[Specification](../spec.md) · [Requirements](../transfer-performance.md#progress-and-timings) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can expand a transfer to see where time was spent without exposing private paths in timing data.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Accurate totals require distinguishing overlapping I/O, restarts and user waiting across multiple journal entries.

## Acceptance criteria

- [x] Measure active intervals locally. Separate preview and confirmed work, exclude approval waits and paused time, and record only phases that ran.
- [x] Measure checks, search, transfer, synchronization, verification, publication and removal where available. Treat a direct ADB pull to the NAS as one combined interval unless separate measurements exist.
- [x] Expose durations in structured plugin results and one Activity summary per transfer. Use aligned values and short bars on a common scale. Preserve file outcomes and label missing historical timings unavailable.
- [x] Use a controlled clock to test a long confirmation delay, skipped search, failure, pause and retry. Never double-count completed work or add personal names, paths or device identifiers to timing records.

## Verification

- 144 focused Python tests passed. A controlled clock covered an hour
  awaiting approval, a day paused, failed checks, Stop, interrupted pulls,
  restart after a removal and independent runs of one Offload plan.
  Timing checkpoint failure did not repeat removal. The CLI and Activity
  agreed without live phase events.
- The Rust timing schema test and seven Activity UI tests passed, including
  historical entries and shared bar widths. TypeScript and focused Ruff
  checks passed. The integrated keyboard check passed in headless Chrome
  at 900 × 600 in both languages and both themes.
- All transfers used synthetic data. No phone or mounted share was tested.

## Blocked by

- [03 Show the active transfer phase immediately](03-transfer-progress.md)
