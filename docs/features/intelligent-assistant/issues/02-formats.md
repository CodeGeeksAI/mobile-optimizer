# 02. Find PDFs and other file formats offline

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 6, 7, 9, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner asks “ci sono dei pdf?” after viewing photos and immediately gets matching
documents, count and total bytes.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

This slice joins shared file criteria to both browsing surfaces.

## Acceptance criteria

- [ ] Match the final suffix case-insensitively regardless of category. Include .PDF and
      reject .pdf.jpg, a directory named pdf and extensionless files.
- [ ] Support multiple extensions, including Office, archives and arbitrary formats such
      as GPX. Combine with source, name, size and date filters and expose grouped counts
      and bytes without double counting.
- [ ] From an unmarked latest-five-photos view show the dated PDF list with editable
      criteria, no marks, no provider call and no stale grid. Test empty and
      mixed-format libraries.
- [ ] Verify the plugin and desktop agree on the file identities, totals and visible
      scope. Document the shared filter.

## Blocked by

None (can start immediately).
