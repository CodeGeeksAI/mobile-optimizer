# 03. Group apps locally by purpose

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#plans-and-preferences) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 5, 6, 8, 10

## What to build

Ask for functional organization without an AI account and get one editable grouping shared by the plugin and desktop.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Both entry points must agree about identity, ambiguity and manual corrections.

## Acceptance criteria

- [ ] Open the same draft from Apps or an Italian or English request. Default to the drawer. Expose one proposal with dynamic categories or a selected template.
- [ ] Combine small groups and split broad ones when useful. Avoid singleton folders and distinguish logical groups from physical folders. Do not invent grid positions.
- [ ] Show unresolved entries under To classify. Let the owner place, describe or leave each unresolved. Account for each eligible entry once without changing the existing launcher.
- [ ] Demonstrate the travel example, an empty inventory and an unknown app with synthetic data. Compare local results across both hosts and desktop with the provider disconnected.

## Blocked by

- [01 Find eligible personal app icons](01-eligible-icons.md)
