# 24. Verify the workflow on Mac, Android and NAS

**Status:** done

[Specification](../spec.md) · [User stories 34, 35, 36, 37, 38, 39, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

A release reviewer can verify the one-click archive and customer handover on actual
supported hardware.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

This acceptance step requires careful evidence from real hardware beyond the
simulated suite.

## Acceptance criteria

- [x] Use disposable media and an authorized Mac, Android phone and mounted NAS. Verify
      the PDF sequence and a learned phrase offline. Record clicks, provider calls,
      timings and byte verification without personal identifiers.
- [x] Check source retention on failed copies, destination substitution, recovery and
      independent customer folders. Confirm old conversations and previews disappear
      from the next operator session.
- [x] Verify the exact simple move uses one confirmation after submission and zero model
      tokens. Keep explicit authorization for each real operation and use only approved
      test files.
- [x] Record dated pass, fail or blocked evidence and remaining gaps. Never treat a
      simulated result, build or skipped device step as real release acceptance.

## Verification

See the [dated hardware record](../acceptance.md) for the offline sequence,
two one-click moves, SMB failures and recovery. Both customer sessions
used the same Android phone. A two-phone handover in the packaged app
remains a separate release check.

## Blocked by

- [23 Verify at least 200 bilingual scenarios](23-regression.md)
