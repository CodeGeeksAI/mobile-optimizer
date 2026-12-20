# 14. Resume safely after USB or storage loss

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 24](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

After a USB interruption or lost NAS connection the owner can resume the same
transfer safely, including after restarting the app.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Partial writes, uncertain completion and repeated retries require durable state and
careful revalidation across both storage endpoints.

## Acceptance criteria

- [ ] Persist verifiable per-file progress on the computer before reporting completion.
      Pause on loss of either endpoint and preserve unverified originals.
- [ ] Offer Resume after identifying the original phone and destination. Recheck
      outstanding sources, operation and destination. A replacement disk at the same
      path or changed plan requires a new review.
- [ ] Verify completed copies before skipping work. Restart incomplete files safely.
      Recover the case where copying finished just before disconnection without
      overwriting or deleting twice.
- [ ] Interrupt a simulated transfer during copying, verification and removal. Reopen
      the job from plugin and UI, retry and compare final files and activity to an
      uninterrupted run.

## Blocked by

- [13 Move verified files and measure the result](13-verified-move.md)
