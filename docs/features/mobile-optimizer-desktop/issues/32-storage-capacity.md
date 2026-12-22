# 32. Read free and used space on the capacity ring

**Status:** done

[Storage 02 · Anello](../storage-ring.md#device-capacity) · [User stories 4, 5, 7](../spec.md#user-stories) · [Acceptance](../storage-ring.md#acceptance)

## What to build

The owner opens Storage and sees how full the active phone is and how much space remains. The ring and the three values describe the same device measurement, even when Android can list only some files.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

The report already supplies capacity in bytes. The work is confined to the gauge, its legend and the way assistive technology reads them.

## Acceptance criteria

- [x] Replace the Storage progress bar with the blue used arc clockwise from 12 o’clock on a mint free-space track. Match the reference diameter and stroke. Keep the existing linear indicator in Overview.
- [x] Derive the arc and one-decimal percentage from unrounded used and total bytes. Center the percentage above **Used**. Right-align **Free**, **Used** and **Total** beside the ring with tabular digits, smaller units, matching swatches and a drive icon for the total.
- [x] Render a continuous free or used ring at 0% and 100%. Preserve a tiny nonzero arc. For zero capacity or an invalid ratio show a neutral ring and a localized unavailable label while keeping valid byte values visible.
- [x] Expose the percentage and its meaning once to assistive technology. Keep the legend understandable without color and hide the decorative artwork from the accessibility tree.
- [x] Test the reference report in English and Italian. Expect **45.3% Used** with **123.0 GB** free, **101.8 GB** used and **224.8 GB** total, and the equivalent comma decimals in Italian. Vary file totals, coverage and cached estimates independently and verify the ring stays unchanged.
- [x] Add a rounding test with 1,500 used bytes out of 2,048. The gauge must show 73.2% in English even though the displayed sizes are 1.5 KB and 2.0 KB. Cover both endpoints and the unavailable state.

## Blocked by

None (can start immediately).
