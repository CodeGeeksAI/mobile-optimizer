# 11. Inspect cleanup groups from Storage

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#cleanup) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can inspect why files are listed for cleanup before selecting anything.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Grouped results need structured evidence and different treatment for regenerable content, user media and aggregate estimates.

## Acceptance criteria

- [ ] Add Cleanup inside Storage. Surface the engine's read-only plan and group details, including counts, bytes, reasons, coverage and media flags. Preserve the existing CLI tables.
- [ ] Include temporary files, thumbnails, gallery bins, installers, WhatsApp sent media, manufacturer rules and global app caches. Keep empty folders separate with zero reclaimed bytes.
- [ ] Separate regenerable items, files to review and personal content. Never infer regenerability from an ambiguous label. Keep personal items unchecked. Treat a cache estimate as an estimate without a file list.
- [ ] Show size comparisons and the largest 50 entries first with access to more. Test overlapping rules, missing cache data, private directories and a wrong-phone plan. Opening a group makes no change.

## Blocked by

None. This ticket can start immediately.
