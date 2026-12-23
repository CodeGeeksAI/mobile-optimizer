# 02. Find PDFs and other file formats offline

**Status:** done

[Specification](../spec.md) · [User stories 6, 7, 9, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner asks “ci sono dei pdf?” after viewing photos and immediately gets matching
documents, count and total bytes.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

This slice joins shared file criteria to both browsing surfaces.

## Acceptance criteria

- [x] Match the final suffix case-insensitively regardless of category. Include .PDF and
      reject .pdf.jpg, a directory named pdf and extensionless files.
- [x] Support multiple extensions, including Office, archives and arbitrary formats such
      as GPX. Combine with source, name, size and date filters and expose grouped counts
      and bytes without double counting.
- [x] From an unmarked latest-five-photos view show the dated PDF list with editable
      criteria, no marks, no provider call and no stale grid. Test empty and
      mixed-format libraries.
- [x] Verify the plugin and desktop agree on the file identities, totals and visible
      scope. Document the shared filter.

## Shared filter

Use `files scan --extension pdf --extension gpx`, enter `pdf, gpx` under
**File extensions**, or pass `"extensions": ["pdf", "gpx"]` in the snapshot criteria.
Each file must match one listed suffix and all other filters. A leading dot is
optional. Scan and snapshot results include per-extension counts and bytes in
`formats` after ranking. For an uncommon suffix, ask “Show .tcx files”.

## Blocked by

None (can start immediately).
