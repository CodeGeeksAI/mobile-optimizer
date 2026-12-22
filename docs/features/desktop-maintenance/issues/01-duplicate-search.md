# 01. Skip recursive searches by default for Copy and Move

**Status:** done

[Specification](../spec.md) · [Requirements](../transfer-performance.md#shared-setting) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can copy a small file to a large NAS without enumerating its contents, or explicitly enable discovery of renamed copies.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The preference changes capacity checks, durable plans, duplicate reuse and the proof required before removing an original.

## Acceptance criteria

- [x] Expose one persistent engine preference in Settings and the standalone CLI, off by default. Share it across phones, volumes and hosts. Preserve the existing command forms and operator isolation.
- [x] Apply the choice to preview, low-space checks, dry run, execution and resume. Bind it to the reviewed plan. A later preference edit must not change an existing plan silently. Exercise older interrupted plans safely.
- [x] With search off, count zero recursive destination walks on a deep tree. Verify the exact target even on a full disk. Keep separate planned names for equal bytes and report conflicts within the batch.
- [x] With search on, reuse a verified renamed match and report its actual path. A different file at the requested path still wins as a conflict. Never count an equal size as proof.
- [x] Test interruptions, a remounted volume, mismatched hashes and competing writers. Preserve SHA-256, exclusive writes and the phone original until a move has verified the copy and rechecked the source. Copy always keeps it.

## Verification

- 94 focused plugin tests passed for transfers, assisted transfers, operator
  sessions and deletion. Simulated Copy and Move counted zero destination
  walks by default on empty and 30-level trees through preview, dry run,
  interruption and resume. A full volume credited verified exact targets
  only with search off.
- Legacy personal jobs retain recursive search. New plans bind the saved
  choice to their fingerprint. Tests covered renamed matches, conflicts
  during hashing and before resumed removal, replacement volumes, failed
  verification and customer isolation in both modes.
- The Rust transfer bridge test passed across separate engine processes.
  Three Settings tests and TypeScript checks passed. The integrated
  900 × 600 smoke check exercised keyboard activation with a simulated
  bridge in Italian and English, light and dark. No real phone or NAS
  was used.

## Blocked by

None. This ticket can start immediately.
