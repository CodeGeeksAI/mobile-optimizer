# 06. Replace searches and refine results safely

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 15, 16, 17, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can move from large videos to recent photos to PDFs and refine the right
results.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Incorrect state transitions can carry hidden marks into a later operation.

## Acceptance criteria

- [ ] Run “mostrami i 5 video più grandi”, “mostrami le ultime 5 foto” and “ci sono dei
      pdf?” in order. Change the results, criteria, ordering and request label on each
      successful search.
- [ ] Clear prior marks on a successful independent search with Undo. Preserve them on
      failed or unresolved searches. Ask before replacing an active plan.
- [ ] Preserve compatible marks and manual exclusions on refinement. Add files only when
      explicitly requested and expose the resulting count.
- [ ] After a top-ten search verify “solo WhatsApp” reranks the library while “fra
      questi” intersects the frozen matches. Include manual edits and both languages.

## Blocked by

- [02 Find PDFs and other file formats offline](02-formats.md)
