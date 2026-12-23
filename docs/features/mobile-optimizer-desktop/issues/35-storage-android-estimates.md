# 35. Distinguish cached Android estimates from measured sizes

**Status:** done

[Storage 02 · Anello](../storage-ring.md#detail-and-scale) · [User stories 5, 7, 43](../spec.md#user-stories) · [Acceptance](../storage-ring.md#acceptance)

## What to build

The owner can recognize Android’s cached estimates as a separate source and understand why they may differ from measured file sizes, including when reading a saved report.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

The cache already has its own status and rows. Clear attribution and a reliable distinction between missing data and a reported zero are the key outcomes.

## Acceptance criteria

- [x] Give **Cached Android categories** its own heading and explanation. State in both languages that Android refreshes estimates roughly daily and that the exact age and any omissions are unknown. Keep the report measurement time distinct from cache age.
- [x] Show only the categories Android supplied, in report order, with localized names, decorative icons, separators and right-aligned sizes. Preserve unknown names and explicit **0 B** entries. Never fill omitted categories with zeros.
- [x] Show the existing localized missing-estimates message when the cache is unavailable. Leave measured sizes, file coverage and device capacity intact. A failed file listing must still allow readable cached estimates.
- [x] Test live and saved simulated reports with a reported zero, a missing category, an unknown name and a missing cache. Use an estimate larger than the measured file total and verify neither the device usage nor the listed-file total changes.
- [x] Verify that reading estimates initiates no additional scan or assistant request and exposes the category names and sizes without depending on the icons.

## Blocked by

None (can start immediately).
