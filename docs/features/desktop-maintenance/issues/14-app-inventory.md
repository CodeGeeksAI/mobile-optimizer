# 14. Find large and unused apps in one list

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#apps) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can search apps, compare their storage and see when Android last recorded use.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Cached size data, limited usage history and vendor classifications need distinct meanings across all interfaces.

## Acceptance criteria

- [x] Add Apps after Files without displacing existing controls. Provide one searchable sortable list with All, Unused and Preinstalled filters and a contextual detail view.
- [x] Show recognizable names when available, package identity in details, size, data, cache and last recorded use. Explain the age of estimates. Keep unknown values separate from zero.
- [x] Default the editable Unused filter to 60 days. Keep missing usage history outside proven inactivity. Preserve the CLI all-apps option and the preinstalled data/cache ranking.
- [x] Distinguish tested, untested, protected and unclassified preinstalled apps. Use existing vendor evidence. Display protection reasons and never infer approval from a suggestion.
- [x] Compare synthetic reports in both hosts and desktop for duplicate display names, a missing label, exactly 60 days, unknown usage and a protected package. Opening details is read-only.

## Verification

- 36 focused Python tests passed on synthetic inputs. They include the
  60-day boundary, unknown usage, partial sizes, primary-profile history,
  the preinstalled data and cache ranking and live protection overrides.
- Running the inventory examples from the Claude guide and generated Codex
  skill against the same fake ADB produced identical anonymous summaries.
  Both use `apps list --unused-days 60 --summary`. The unfiltered local CLI
  still defaults to zero days.
- The Rust `actual_plugin_through_native_bridge` test passed, including
  rejection of a different phone. TypeScript and three Apps desktop tests
  passed using the CLI fixture. They check keyboard access, duplicate and
  missing labels, filtering, sorting, local details and late results.
- Headless Chrome exercised mock inventory rows in English and Italian
  with both themes at 900 × 600. Comparison bars were visible at 1250 × 840.
  Physical-device checks remain in ticket 31.

## Blocked by

None. This ticket can start immediately.
