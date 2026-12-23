# 36. Read and refresh the complete Storage report at any window size

**Status:** done

[Storage 02 · Anello](../storage-ring.md#reading-order-and-layout) · [User stories 5, 6, 7, 43](../spec.md#user-stories) · [Acceptance](../storage-ring.md#acceptance)

## What to build

The owner sees one coherent Storage report for the active phone, can resize or refresh it and can reopen a clearly dated copy offline. Preserve the controls and interactions in the sidebar, Overview and assistant.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

This ticket integrates the four sections and checks the interactions between window size, language, scan state and the active phone.

## Acceptance criteria

- [x] Place **Internal storage** on the left and the clock, UTC measurement time with seconds and **Refresh** on the right. Use the specified card spacing, typography and theme colors. Keep the native window and navigation behavior unchanged.
- [x] At 1520 × 1080 pair capacity and measured files in a 58/42 split with aligned card edges. Use a separate 68/32 split for the stacked type and folder tables beside the Android estimates. Put **Largest files** below at full width. Retain both grids at 1240 × 780.
- [x] Below 880 px of usable report width, stack capacity, measured files, types, folders, Android estimates and largest files in that order. At 900 × 600 allow one vertical scroll area. Wrap long paths and labels, hide decorative bars first and keep numbers with units.
- [x] Give Refresh a visible focus indicator. On activation clear the old report and its assistant context, announce progress and prevent overlapping scans. Exercise a failed refresh followed by retry. Publish only one current measurement and ignore late results after a phone switch or disconnect.
- [x] Reopen a saved report offline with its original timestamp, disconnected label and no Refresh control. Distinguish an absent report from an unreadable one. Test two profiles and a reconnect with a newer measurement.
- [x] Verify with simulated reports that opening, refreshing, resizing and switching language or theme leave the file selection and phone untouched and make no AI requests. Resizing or changing appearance or language must not rescan the phone.
- [x] Run the focused Storage tests and the desktop checks from the design specification. Inspect both languages in each theme at all three window sizes. Record the 12 combinations, including clipping, contrast, keyboard focus, reading order and horizontal overflow. Mark unverified checks explicitly.

## Verification

See the [desktop visual checks](../storage-ring.md#desktop-visual-checks) for all twelve configurations and test boundaries.

## Blocked by

- [32 Read free and used space on the capacity ring](32-storage-capacity.md)
- [33 See which files Android could measure](33-storage-measured-files.md)
- [34 Compare file types, heavy folders and large files](34-storage-rankings.md)
- [35 Distinguish cached Android estimates from measured sizes](35-storage-android-estimates.md)
