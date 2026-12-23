# 33. See which files Android could measure

**Status:** done

[Storage 02 · Anello](../storage-ring.md#measured-files) · [User stories 5, 7, 9](../spec.md#user-stories) · [Acceptance](../storage-ring.md#acceptance)

## What to build

The owner can read the number and size of files listed under the scanned folder and tell whether the result is complete, partial or unavailable. A missing measurement must never look like an empty folder.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

Coverage and nullable measurements already arrive together. The main risk is losing the difference between zero results and an incomplete scan.

## Acceptance criteria

- [x] Show **Accessible files** with the reported root and a folder icon. Keep the full root readable when it wraps. Display **Files** and **Size** as prominent values separated by a vertical rule, with subdued units.
- [x] Use the active language, grouped integer counts and the existing size conversion. In simulated reports verify **10,000** and **26.1 GB** in English, **10.000** and **26,1 GB** in Italian. Also check four-digit grouping.
- [x] On a complete empty scan show zero files, **0 B** and the empty message. On a partial scan keep the returned values and an info button that explains coverage on hover, focus or activation, including when zero files were listed.
- [x] For an unavailable listing explain the limitation and omit empty rankings. Show any missing measurement as unavailable. Preserve any independently supplied value and keep phone capacity and Android estimates readable.
- [x] Test each coverage state through the visible report, including a partial scan with and without results and a missing count or size. Verify the explanation is available by keyboard and that the file total is never presented as reclaimable space.

## Blocked by

None (can start immediately).
