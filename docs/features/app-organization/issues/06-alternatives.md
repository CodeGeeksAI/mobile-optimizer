# 06. Compare organization strategies

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#plans-and-preferences) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 6, 7, 12, 14

## What to build

Compare a chosen strategy with an alternative while preserving the original draft and its locks.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

Ranking must handle incomplete usage, icon and grid data without misleading the owner.

## Acceptance criteria

- [ ] Support combinations of function, context, minimalism, frequency and icon color when evidence permits. Offer to keep frequently used icons outside folders.
- [ ] When only last use is known, do not rank by frequency. When icon colors are unavailable, explain the gap. Show unknown page counts explicitly.
- [ ] Generate only the requested alternative. Compare strategy, folder count, page count when known and icons outside folders. Switching versions keeps edits and locks isolated.
- [ ] Test a known grid, a missing grid, conflicting constraints and missing measurements. Ensure opening comparison never sends an extra provider request.

## Blocked by

- [05 Edit pages, folders and locked placements](05-visual-editor.md)
