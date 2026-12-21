# 19. Stop and resume dependent operations safely

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 34, 35, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can safely recover when one part of a multi-step request stops midway.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The transfer journal and independent destructive approvals must stay consistent
under failure.

## Acceptance criteria

- [ ] Exercise a NAS move followed by a screenshot deletion. Count overlaps once, ask
      about conflicts and require separate reviews and approvals.
- [ ] Simulate stop, full storage, USB disconnect, lost NAS and uncertain removal. Do
      not start a later dependent or destructive step. Stop at a safe boundary and
      retain verified progress.
- [ ] Show completed, retained, uncertain and pending items with cause and resume
      options. Recheck original phone, destination and remaining identities before a
      newly approved resume.
- [ ] Verify that completed files are neither double counted nor removed again. Report
      measured free space when available and preserve the local journal.

## Blocked by

- [05 Stop requests and discard obsolete answers](05-progress.md)
- [18 Prepare a verified NAS move in one request](18-move.md)
