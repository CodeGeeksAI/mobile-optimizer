# 12. Answer complex phone goals from measured evidence

**Status:** done

[Specification](../spec.md) · [User stories 3, 5, 14](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Turn a broader goal into bounded read-only checks and a short answer grounded in what the plugin actually measured.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Multiple conditions, missing data and estimates must survive planning and explanation.

## Acceptance criteria

- [x] Support the installed diagnostic, history, totals and reclaim capabilities through typed goal variants. Accept only available checks with validated parameters. Decline arbitrary commands, unrelated topics and uninstalled features with a supported alternative.
- [x] For “Ho bisogno di 20 GB senza toccare le foto” calculate eligible bytes locally, remove overlaps, protect exclusions and report any shortfall. No promised savings from a copy, implicit cleanup or inferred cause of slowness.
- [x] For “How much space will videos from 2025 use?” retain the year and file scope or ask a targeted question. An empty provider object or a global capacity summary cannot count as a successful answer.
- [x] Show measured values, estimates, time, coverage and missing evidence separately. Return completed checks and remaining work at a limit. Respect independent reviews for any subsequent destructive steps.
- [x] Verify on both surfaces that every reported number can be traced to a tool result. Neither provider prose nor metadata can override these results.

## Verification

Verified dated totals, historical queries, reclaim shortfall and slowness checks against local measurements. CLI and desktop tests check retained scope, incomplete evidence, timestamps, zero-provider totals and rejection of arbitrary actions.

## Blocked by

- [10 Validate meaning without reparsing the whole sentence](10-meaning.md)
