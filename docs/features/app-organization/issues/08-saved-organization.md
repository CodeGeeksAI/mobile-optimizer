# 08. Suggest placements for newly seen apps

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#plans-and-preferences) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 15, 16

## What to build

Save a chosen organization and suggest additions for that phone after reconnecting.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Inventory comparisons must distinguish new entries from visibility gaps and unrelated phones.

## Acceptance criteria

- [ ] Save a named organization with its eligible inventory baseline for one phone and view. Distinguish this record from observed state and recovery data.
- [ ] Remember a grouping correction only on explicit request. Show how to change or forget it without creating a placement lock. Support local inspection when disconnected.
- [ ] On reconnect use the next authorized refresh to suggest placements for newly seen entries. Allow acceptance into the draft or dismissal. Distinguish partial coverage from a verified addition or removal.
- [ ] Exercise a renamed label, a partial scan, two phones with the same friendly name and a forgotten preference. No silent scan, AI call or phone change on connection.

## Blocked by

- [05 Edit pages, folders and locked placements](05-visual-editor.md)
