# 27. Review and apply chosen space-saving steps

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#a-common-review-for-every-change) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can follow a combined plan one action at a time and see actual progress toward the goal.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Failures in a verified transfer or a changed package must prevent unsafe downstream actions without losing completed work.

## Acceptance criteria

- [ ] Present a compact review per operation with exact targets, effect and recoverability. Preserve one approval per app or independent destructive action. Never offer blanket execution.
- [ ] Recheck phone, version, protections, volume and evidence before each step. Preserve exclusions and reuse existing verified transfer, cleanup and app paths. A failed prerequisite stops dependent work.
- [ ] Update Activity and observed free space without adding estimates to measured changes. Show retained, skipped, failed and uncertain items. Recompute the gap without proposing previously excluded files as selected.
- [ ] Exercise a transfer followed by deletion, a disconnected NAS, a newly protected package, repeated cache entry and an interrupted step. Verify fresh review on resumption and no replay of completed changes.

## Blocked by

- [12 Clear generated thumbnails and empty folders safely](12-technical-cleanup.md)
- [13 Review individual cleanup files and preserve recovery](13-recoverable-cleanup.md)
- [15 Review and uninstall one app](15-app-removal.md)
- [20 Clear app caches once from Cleanup or Performance](20-cache-trim.md)
- [26 Build a combined plan for a space goal](26-space-plan.md)
