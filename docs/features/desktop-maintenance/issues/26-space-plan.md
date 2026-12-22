# 26. Build a combined plan for a space goal

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#build-and-review-an-optimization-plan) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can select files, cleanup opportunities and app actions toward one target and see what still needs to be found.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Overlaps between file identities, package totals and global caches can inflate savings and violate exclusions.

## Acceptance criteria

- [ ] Extend the existing space goal into a shared editable plan for the active phone. Show a progress bar, included and excluded actions, estimates, coverage and shortfall after each edit.
- [ ] Count each installer once across file and cleanup results. Count global cache trimming once. Avoid adding overlapping app/cache estimates or treating unknown bytes as recoverable. A copy contributes zero.
- [ ] Keep explicit exclusions such as photos across every source. Resolve conflicting actions before review and never expand the chosen set automatically. Report 1.8 GB remaining when 8.2 GB contributes to a 10 GB goal.
- [ ] Test manual edits, missing measurements, partial scans, duplicate candidates, an excluded personal file and a phone switch. Preparing or reopening the plan never authorizes a change.

## Blocked by

- [11 Inspect cleanup groups from Storage](11-cleanup-groups.md)
- [14 Find large and unused apps in one list](14-app-inventory.md)
