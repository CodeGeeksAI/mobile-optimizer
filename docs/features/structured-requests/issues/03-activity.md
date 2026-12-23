# 03. Show verified progress and uncertain removals in Activity

**Status:** done

[Specification](../spec.md) · [User stories 10](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Let an owner close the app after an interruption and still see what happened before resuming.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Durable records and retry behavior must match the physical effects of a transfer.

## Acceptance criteria

- [x] Interrupt after verified publication and simulate a lost USB removal reply. Before resume, verify copied bytes, pending work and the corresponding durable per-phone journal evidence.
- [x] Render trash and move with a copied item and a retained, refused, missing or uncertain original as incomplete with the precise reason. Reconcile the job, Activity and assistant summaries.
- [x] Restart, inspect and resume with fresh review. Preserve the existing journal format or support prior entries. Reconcile each item exactly once without double-counting bytes or retrying an uncertain removal blindly.
- [x] Keep dependent destructive actions blocked. Compare observed phone space with selected bytes separately and verify available recovery after interruption.

## Verification

Synthetic stop and USB loss scenarios verify the independent journal reader, the state after restart and the exact records after resume. Tests also cover an interruption after a journal write, trash removal uncertainty and retained originals in Activity. The Rust bridge and React checks distinguish partial results from paused work.

## Blocked by

- [01 Capture the reported failures as shared scenarios](01-replay.md)
