# 08. Mark files without starting an operation

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 16, 17](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can browse, mark files and undo a selection edit without being asked for a
destination or authorizing any operation.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

The selection has to remain stable during progressive loading, sorting and manual
exclusions.

## Acceptance criteria

- [ ] Expose an exact selection of file identities and totals to the CLI workflows and
      desktop. Keep browsing, highlighting a row and checking it distinct.
- [ ] Allow mark, unmark, select matching items, clear and undo. Preserve explicit
      exclusions through sorting and narrowing. Show selected and matching counts and
      total bytes separately.
- [ ] Show the scope of a bulk selection if scanning is incomplete. Do not add later
      arrivals silently to an already reviewed set. Empty selections cannot prepare
      changes.
- [ ] Exercise a manual deselection, a narrower filter, undo and a late scan result.
      Verify the same exact identities and no phone changes.

## Blocked by

- [05 Browse a large collection progressively](05-file-browser.md)
