# 01. Find eligible personal app icons

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#inventory-and-scope) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 1–4

## What to build

Open Organize apps and see which personal icons can be grouped, with a clear explanation of incomplete coverage.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Launchability, visibility and component identity are separate observations across Android versions.

## Acceptance criteria

- [ ] Expose the same read-only inventory through the plugin and Apps. Show local names where available, an explicit unknown state and aggregate coverage in chat.
- [ ] Keep multiple launchable entries from one package distinct. Resolve duplicate labels locally without using labels as identifiers. Exclude services and synthetic settings entries.
- [ ] Exclude work, private, hidden and protected apps. When visibility cannot be established, support owner-selected visible icons for local planning only. Never promote manual selection to verified visibility.
- [ ] Test identical labels, two components, a missing label, a profile switch and unavailable visibility. Verify no remote call or phone change and no regression to the existing Apps inventory.

## Blocked by

None (can start immediately).
