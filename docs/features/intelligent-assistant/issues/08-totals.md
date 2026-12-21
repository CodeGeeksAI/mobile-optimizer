# 08. Answer totals and explain incomplete results

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 10, 11, 12, 29](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner understands the scope of a number, including when no files were found or a
scan was incomplete.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The shared counting and coverage rules must remain consistent under partial scans.

## Acceptance criteria

- [ ] Answer “quanto pesano in totale?” from the intended result or selection without
      navigating. Ask when scope is ambiguous. Deduplicate overlapping formats and
      report measured bytes locally.
- [ ] On zero matches, test nearby supported alternatives locally and display actual
      counts as optional filters. Keep criteria unchanged until the owner chooses.
- [ ] Distinguish no matches, unreadable sources, failure and cancellation. Explain the
      missing scope, known reason or uncertainty, and how to rescan even when zero
      matches are visible.
- [ ] For “all” on a partial scan offer review of the exact found subset or rescan. Do
      not mark automatically on failed or cancelled scans. Both interfaces report the
      same coverage.

## Blocked by

- [02 Find PDFs and other file formats offline](02-formats.md)
