# 13. Review one exact arrangement

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#approval-and-recovery) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 20, 21

## What to build

Inspect a complete change list and the recovery status before issuing one single-use approval in a simulated supported configuration.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The approval must bind the entire scope and reject drift, replay and wrong-device use.

## Acceptance criteria

- [ ] Show counts and details for moves, new and renamed folders, unresolved or excluded items and snapshot readiness. Disable Apply on unsupported, incomplete or nonrecoverable layouts.
- [ ] Bind a single-use decision to the exact plan, active phone, profile, launcher and version, target view and starting arrangement. Revalidate all of them at confirmation.
- [ ] Keep previews read-only. Require the explicit confirmation control or confirmed CLI review. Reject edits, stale snapshots, token reuse and chat-only approval.
- [ ] Simulate a valid review and one change to each binding. Assert zero device actions for refusals and keep production execution unavailable.

## Blocked by

- [12 Manage recoverable layout history](12-layout-history.md)
