# 15. Recover an interrupted simulation

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#approval-and-recovery) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 21–26

## What to build

Recover safely from a simulated partial change by keeping the layout, resuming or restoring an original snapshot.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Crash recovery must reconcile observed state, prevent duplicate actions and preserve the original snapshot.

## Acceptance criteria

- [ ] After interruption or restart, check the original phone and launcher and read the view again. Reconcile observed and journaled work. Never replay a move with uncertain outcome.
- [ ] Offer Keep without further device actions. Offer Resume for verified remaining work or Restore for a compatible snapshot. Each requires a fresh preview and approval before any move.
- [ ] Verify final layout and journal each outcome. Protect the original snapshot until resolution. Handle interruption during restoration without claiming success or losing evidence.
- [ ] Test disconnect before and after a move, external edits, a different phone, an incompatible launcher, a missing app and a successful round trip. Use simulated changes only.

## Blocked by

- [14 Verify each simulated launcher change](14-verified-moves.md)
