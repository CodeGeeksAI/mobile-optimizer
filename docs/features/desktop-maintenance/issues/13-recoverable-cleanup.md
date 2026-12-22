# 13. Review individual cleanup files and preserve recovery

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#cleanup) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can keep a single sent photo, archive a selection or safely reclaim space with local trash.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The old group operation deletes permanently. Per-file exclusions, media approval and recovery must survive changing evidence and partial transfers.

## Acceptance criteria

- [ ] Apply [ADR 0006](../../../adr/0006-recover-personal-files-during-cleanup.md). Preview personal files and potentially valuable items, allow individual exclusions and offer verified archiving or local trash by default for deletion.
- [ ] Bind each choice to exact reviewed files on the active phone. Preserve explicit media approval and a separate deliberate permanent choice. Never silently call permanent group removal as a fallback.
- [ ] Retain existing explicit CLI group behavior and expose the new recoverable workflow to both hosts. Reuse shared verification, guarded removal, recovery records and Activity.
- [ ] Test a sent photo with no other copy, an excluded installer, a full or disconnected trash volume and an interrupted batch. Keep unverified originals and demonstrate recovery of a verified item.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [11 Inspect cleanup groups from Storage](11-cleanup-groups.md)
