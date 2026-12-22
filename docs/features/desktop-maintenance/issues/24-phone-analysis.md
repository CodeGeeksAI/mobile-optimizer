# 24. Run a complete phone analysis from Overview

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#automatic-readings-and-deliberate-analysis) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

One action produces a read-only report across storage, cleanup, apps, health and performance without an AI account.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Coordinating several device reads without duplicating scans or leaking stale results requires careful cancellation and ownership rules.

## Acceptance criteria

- [ ] Expose Analyze phone in Overview and the equivalent plugin workflow. Explicitly start expensive checks only on request. Coordinate compatible reads and avoid interference with approved operations.
- [ ] Show a compact persistent indication of completed, current and pending checks, Stop and a way back to results. Keep completed findings visible if another check fails.
- [ ] Open a finding in its existing section without repeating an equivalent fresh scan. Preserve context on return and revalidate before a change. Do not equate opening a finding with selection or approval.
- [ ] Verify local operation with zero provider calls, navigation during a slow scan, denied access, stop, disconnect and late results after a phone or customer switch. Assert no phone mutation.

## Blocked by

- [11 Inspect cleanup groups from Storage](11-cleanup-groups.md)
- [14 Find large and unused apps in one list](14-app-inventory.md)
- [19 Inspect memory and CPU in Diagnostics](19-performance.md)
