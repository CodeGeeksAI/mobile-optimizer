# 14. Find large and unused apps in one list

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#apps) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can search apps, compare their storage and see when Android last recorded use.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Cached size data, limited usage history and vendor classifications need distinct meanings across all interfaces.

## Acceptance criteria

- [ ] Add Apps after Files without displacing existing controls. Provide one searchable sortable list with All, Unused and Preinstalled filters and a contextual detail view.
- [ ] Show recognizable names when available, package identity in details, size, data, cache and last recorded use. Explain the age of estimates. Keep unknown values separate from zero.
- [ ] Default the editable Unused filter to 60 days. Keep missing usage history outside proven inactivity. Preserve the CLI all-apps option and the preinstalled data/cache ranking.
- [ ] Distinguish tested, untested, protected and unclassified preinstalled apps. Use existing vendor evidence. Display protection reasons and never infer approval from a suggestion.
- [ ] Compare synthetic reports in both hosts and desktop for duplicate display names, a missing label, exactly 60 days, unknown usage and a protected package. Opening details is read-only.

## Blocked by

None. This ticket can start immediately.
