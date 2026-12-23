# 03. Show the active transfer phase immediately

**Status:** done

[Specification](../spec.md) · [Requirements](../transfer-performance.md#progress-and-timings) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner sees what is happening even when checking one file takes longer than copying it.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The existing progress channel reports completed items. Phase events must cross the engine and bridge without advancing the recovery cursor.

## Acceptance criteria

- [x] Emit an observable phase before slow work, including during preview. Cover destination checks, a search when performed, copying, verification and approved removal in transfers and Offload.
- [x] Use one localized phase, a familiar icon, one slim progress bar and a completed-file count when known. Use indeterminate progress for unknown work. Keep Stop accessible.
- [x] Omit skipped phases. Reuse of an identical copy must not look like a new transfer. Preserve machine-readable results and existing per-file progress semantics.
- [x] Delay the first file in a simulated run. Assert the phase appears first, no false completion occurs, and stale events after stop, resume or phone change cannot update a different job.

## Verification

- 93 focused Python tests passed for transfers and Offload. A simulated
  first pull waited on a gate while the test read the copying phase and
  zero completed files. Coverage included low space, reuse, removal and
  resume from an existing cursor. JSON clients opt in with `--phases`.
- The Rust bridge fixture passed with real engine subprocesses and fake
  ADB. It distinguished preview events, a resumed copy and a move reusing
  identical files without a copying phase.
- 22 transfer UI tests and six focused goal tests passed, including
  keyboard Stop in both theme settings, Italian and English labels,
  late events, mismatched phones and a new channel for the same plan.
  TypeScript and Ruff checks passed. No device or mounted share was used.

## Blocked by

None. This ticket can start immediately.
