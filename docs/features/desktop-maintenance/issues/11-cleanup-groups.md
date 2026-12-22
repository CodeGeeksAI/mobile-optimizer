# 11. Inspect cleanup groups from Storage

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#cleanup) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can inspect why files are listed for cleanup before selecting anything.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Grouped results need structured evidence and different treatment for regenerable content, user media and aggregate estimates.

## Acceptance criteria

- [x] Add Cleanup inside Storage. Surface the engine's read-only plan and group details, including counts, bytes, reasons, coverage and media flags. Preserve the existing CLI tables.
- [x] Include temporary files, thumbnails, gallery bins, installers, WhatsApp sent media, manufacturer rules and global app caches. Keep empty folders separate with zero reclaimed bytes.
- [x] Separate regenerable items, files to review and personal content. Never infer regenerability from an ambiguous label. Keep personal items unchecked. Treat a cache estimate as an estimate without a file list.
- [x] Show size comparisons and the largest 50 entries first with access to more. Test overlapping rules, missing cache data, private directories and a wrong-phone plan. Opening a group makes no change.

## Verification

- All 15 Python tests matching `cleanup` passed. The new cases cover
  first-match rules, private paths, manufacturer bins, ambiguous thumbnails,
  missing and zero cache estimates, partial scans, reuse of scan results,
  distinct plans, paging and wrong-phone rejection.
- Rust `actual_plugin_through_native_bridge` passed with a simulated ADB
  device. The plugin and typed bridge agree on the plan and folder details.
  Another phone cannot open the same managed plan.
- All 10 tests in `cleanup.test.tsx` and `storage.test.tsx` passed, as did
  TypeScript checking. Synthetic IT/EN tests cover both theme settings,
  keyboard navigation, the first 50 items, more results, plan reuse and a
  delayed reply after switching phones. Inspection invokes only reads.
- No physical phone was used. Window layout is part of the integrated visual
  checks.

A headless Chrome check rendered partial coverage, a cache estimate, installers,
personal media and empty folders at 900 × 600 in both languages and themes.
The sidebar remained visible without scrolling.

## Blocked by

None. This ticket can start immediately.
