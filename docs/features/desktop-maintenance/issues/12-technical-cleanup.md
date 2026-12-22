# 12. Clear generated thumbnails and empty folders safely

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#cleanup) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can remove confirmed regenerable thumbnails and tidy empty folders without touching personal media.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Direct cleanup is irreversible and an item can change after the group was measured.

## Acceptance criteria

- [ ] Review explicitly chosen groups against a phone-bound plan. Explain regeneration and the absence of a recovery copy. Keep empty folders a separate choice with no claimed space gain.
- [ ] Recheck item identity and folder emptiness. Never expand a group at execution or cross protected paths. Use the existing guarded removal path. Refuse uncertain classification.
- [ ] Verify a changed thumbnail, a newly populated folder, refused removal, dry run and wrong device. Report removed and remaining counts, journal actual outcomes and remeasure free space where possible.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [11 Inspect cleanup groups from Storage](11-cleanup-groups.md)
