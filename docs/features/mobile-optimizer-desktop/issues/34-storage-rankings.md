# 34. Compare file types, heavy folders and large files

**Status:** done

[Storage 02 · Anello](../storage-ring.md#detail-and-scale) · [User stories 5, 7, 11](../spec.md#user-stories) · [Acceptance](../storage-ring.md#acceptance)

## What to build

The owner can identify the largest file types and folders by size, compare them within each table and read the complete list of largest files below.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

Two independent scales, three table formats and long localized content must stay readable without losing the underlying measurements.

## Acceptance criteria

- [x] Show the localized file type with the specified tinted icon, grouped file count and size. Give unknown types a neutral icon and keep their original names. For folders show an icon and the full wrapping path.
- [x] Align the numeric columns and their headers to the right using tabular digits. Keep a rounded comparison bar inside each size cell for types and folders. Leave the exact size readable when there is too little space for a bar.
- [x] Scale each table by its own largest byte value. In a simulated report a 6 GB type beside a 20 GB type fills 30% of its track, while a 6 GB folder beside a 12 GB folder fills 50%. Changing a folder size leaves type bars unchanged.
- [x] Give zero bytes no fill, including in an all-zero table. Preserve a visible mark for a tiny positive row when space permits. Hide decorative icons and bars from assistive technology.
- [x] Preserve every reported row and the engine’s order. Keep **Largest files** with full path, type, UTC modification date and size. Omit only empty rankings. Use named tables with column headers and keep rows read-only.
- [x] Test both languages with more than three folders, a long path, an unknown type, four-digit counts, mixed units, zero and tiny rows. Verify that every value is available without hovering and that no file is selected.

## Blocked by

None (can start immediately).
