# 26. Build a combined plan for a space goal

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#build-and-review-an-optimization-plan) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can select files, cleanup opportunities and app actions toward one target and see what still needs to be found.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Overlaps between file identities, package totals and global caches can inflate savings and violate exclusions.

## Acceptance criteria

- [x] Extend the existing space goal into a shared editable plan for the active phone. Show a progress bar, included and excluded actions, estimates, coverage and shortfall after each edit.
- [x] Count each installer once across file and cleanup results. Count global cache trimming once. Avoid adding overlapping app/cache estimates or treating unknown bytes as recoverable. A copy contributes zero.
- [x] Keep explicit exclusions such as photos across every source. Resolve conflicting actions before review and never expand the chosen set automatically. Report 1.8 GB remaining when 8.2 GB contributes to a 10 GB goal.
- [x] Test manual edits, missing measurements, partial scans, duplicate candidates, an excluded personal file and a phone switch. Preparing or reopening the plan never authorizes a change.

## Verification

- Six focused Python tests passed for space planning and phone analysis.
  The simulated scan reads shared storage and disk statistics once. Edits
  need no phone access and preserve exclusions, unknown estimates, cache
  accounting and the 1.8 GB gap. Conflicting operations are rejected.
- The Rust integration test passed through the real CLI and simulated ADB,
  including a different phone and a photo exclusion.
- TypeScript and 17 desktop tests passed across the planner, Overview and
  recoverable cleanup. Keyboard navigation, both themes, English and Italian,
  manual edits, reopening and a late response after switching phones were exercised.
- Applying actions belongs to ticket 27. Physical checks remain in ticket 31.

An integrated Chrome smoke check at 900 × 600 in both languages and themes
covered an 8.2 GB selection against a 10 GB target with simulated data.

## Blocked by

- [11 Inspect cleanup groups from Storage](11-cleanup-groups.md)
- [14 Find large and unused apps in one list](14-app-inventory.md)
