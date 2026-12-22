# 28. Open maintenance views and answer measured questions

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#one-goal-across-sections) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can ask in Italian or English about apps, cleanup, health, performance or saved diagnostics and see the matching editable view.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The existing request path often targets Files. New typed destinations must preserve manual state, capability limits and local privacy.

## Acceptance criteria

- [x] Extend the shared capability catalog, help and validated request contract. Resolve common requests locally and accept supported host interpretations without starting a second provider call. Preserve file requests.
- [x] Route “Quali app non uso da sei mesi?” to Apps with the visible condition. Keep unknown usage separate. Open a specific cleanup group, answer a slowness question and distinguish current readings from dated history.
- [x] Use the same manual state and active phone as clicks. Preserve unrelated marks, clarify ambiguous references and reject stale turns, unknown fields, unsupported operations and lost qualifiers.
- [x] Keep names, packages, usage history, paths, processes and identifiers local. Test offline handling, permitted aggregate explanation, disclosure refusal and failed providers. No remote output can execute an action.

## Blocked by

- [11 Inspect cleanup groups from Storage](11-cleanup-groups.md)
- [14 Find large and unused apps in one list](14-app-inventory.md)
- [23 Compare dated readings in diagnostic History](23-diagnostic-history.md)

## Verification

- 400 focused Python checks passed, including local and host parity,
  calendar-month thresholds, missing capabilities, dropped qualifiers,
  stale or unrelated input, saved measurements and simulated provider
  failures. Storage explanations expose only the approved aggregates.
- Three native conversation tests passed. The desktop receives typed
  settings through the local history resolver. Provider responses cannot
  open these views or pass a command to a control.
- TypeScript and five focused desktop cases passed. They cover switching
  sections with marked files, editing the inactive-app threshold, opening
  one cleanup group, late replies after manual edits, bilingual help and
  offline diagnostic dates without a storage snapshot. All inputs were
  simulated. Physical-device checks remain in ticket 31.
- A 900 × 600 Chrome check used the real local request resolver and a
  simulated phone, in both languages and themes. An open archive draft
  no longer blocks the unrelated unused-app question. A regression test
  confirms that returning to Files keeps the draft intact.
