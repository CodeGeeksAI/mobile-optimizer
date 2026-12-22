# 13. Review individual cleanup files and preserve recovery

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#cleanup) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can keep a single sent photo, archive a selection or safely reclaim space with local trash.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The old group operation deletes permanently. Per-file exclusions, media approval and recovery must survive changing evidence and partial transfers.

## Acceptance criteria

- [x] Apply [ADR 0006](../../../adr/0006-recover-personal-files-during-cleanup.md). Preview personal files and potentially valuable items, allow individual exclusions and offer verified archiving or local trash by default for deletion.
- [x] Bind each choice to exact reviewed files on the active phone. Preserve explicit media approval and a separate deliberate permanent choice. Never silently call permanent group removal as a fallback.
- [x] Retain existing explicit CLI group behavior and expose the new recoverable workflow to both hosts. Reuse shared verification, guarded removal, recovery records and Activity.
- [x] Test a sent photo with no other copy, an excluded installer, a full or disconnected trash volume and an interrupted batch. Keep unverified originals and demonstrate recovery of a verified item.

## Verification

- `cleanup show` supplies the file identities used by `files select`, preview,
  transfer and deletion in the current phone and customer session. Rows
  outside the shared file workflow, including excluded cache and thumbnail
  directories, remain inspection only. Permanent group removal stays an
  explicit CLI operation.
- 153 focused Python tests passed. The cleanup scenarios exercise a sent
  photo recovered byte for byte, failed verification, a USB interruption,
  full and disconnected trash volumes, an excluded installer and a
  same-size replacement after archive review.
- The Rust bridge identity test, TypeScript checking and 35 desktop tests
  passed. The new English and Italian cases cover inspection without a mark,
  preserved exclusions, renewed approval, unavailable trash and media
  approval for a move. Tests used synthetic phones and local fixtures only.

## Blocked by

None. [08](08-change-review.md) and [11](11-cleanup-groups.md) are complete.
