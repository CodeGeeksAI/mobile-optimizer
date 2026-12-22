# 12. Clear generated thumbnails and empty folders safely

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#cleanup) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can remove confirmed regenerable thumbnails and tidy empty folders without touching personal media.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Direct cleanup is irreversible and an item can change after the group was measured.

## Acceptance criteria

- [x] Review explicitly chosen groups against a phone-bound plan. Explain regeneration and the absence of a recovery copy. Keep empty folders a separate choice with no claimed space gain.
- [x] Recheck item identity and folder emptiness. Never expand a group at execution or cross protected paths. Use the existing guarded removal path. Refuse uncertain classification.
- [x] Verify a changed thumbnail, a newly populated folder, refused removal, dry run and wrong device. Report removed and remaining counts, journal actual outcomes and remeasure free space where possible.

## Verification

- All 91 focused Python tests matching cleanup, trash, recovery or restore
  passed. The new cases cover same-size replacements, late additions, protected
  paths, occupied folders, wrong phones, tampering, missing evidence, refusal,
  interruption and single-use approval. A synthetic shell check with a stubbed
  Android stat command also retained a changed file and a newly occupied folder.
- Rust `actual_plugin_through_native_bridge` passed against simulated adb,
  including review, execution and replay refusal.
- TypeScript checking and 17 Cleanup, Storage and Activity component tests
  passed. They cover keyboard confirmation in both themes, Italian cancellation,
  a switched phone, a stale reply and partial results.
- Integrated window checks are separate. No physical phone was used.

An integrated Chrome smoke check opened the empty folder cleanup review at
900 × 600 with a simulated bridge in both languages and both themes.
The check stopped at the confirmation screen.

## Blocked by

None. [08](08-change-review.md) and [11](11-cleanup-groups.md) are complete.
