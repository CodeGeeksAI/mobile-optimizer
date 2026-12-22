# 28. Open maintenance views and answer measured questions

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#one-goal-across-sections) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can ask in Italian or English about apps, cleanup, health, performance or saved diagnostics and see the matching editable view.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The existing request path often targets Files. New typed destinations must preserve manual state, capability limits and local privacy.

## Acceptance criteria

- [ ] Extend the shared capability catalog, help and validated request contract. Resolve common requests locally and accept supported host interpretations without starting a second provider call. Preserve file requests.
- [ ] Route “Quali app non uso da sei mesi?” to Apps with the visible condition. Keep unknown usage separate. Open a specific cleanup group, answer a slowness question and distinguish current readings from dated history.
- [ ] Use the same manual state and active phone as clicks. Preserve unrelated marks, clarify ambiguous references and reject stale turns, unknown fields, unsupported operations and lost qualifiers.
- [ ] Keep names, packages, usage history, paths, processes and identifiers local. Test offline handling, permitted aggregate explanation, disclosure refusal and failed providers. No remote output can execute an action.

## Blocked by

- [11 Inspect cleanup groups from Storage](11-cleanup-groups.md)
- [14 Find large and unused apps in one list](14-app-inventory.md)
- [23 Compare dated readings in diagnostic History](23-diagnostic-history.md)
