# 14. Keep the answer, filters and files in sync

**Status:** done

[Specification](../spec.md) · [User stories 4, 6, 7, 9, 14](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Show what is happening during a request and make it obvious which results belong to the latest successful turn.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Multi-turn rendering and out-of-order replies need deterministic UI checks across both languages.

## Acceptance criteria

- [x] Show progress immediately during interpretation, scan and preparation. Allow typing, Stop and a new request. An older response cannot overwrite the newest view, error, clarification or selection.
- [x] Replay largest videos, latest photos, “ci sono dei PDF?” and “copiali”. Replace the prior request, filters, rows, preview, response and marks together on each successful independent search. Keep the current list for totals and restore prior state with Undo without approval.
- [x] Compare “solo WhatsApp” with “fra questi”. Rerank the first across the library and intersect frozen IDs for the second. Preserve compatible manual exclusions and ask before replacing an active plan.
- [x] Keep the primary answer short. Distinguish zero matches from incomplete coverage and a failed scan. Show relevant gaps and known cause clearly without unrelated exclusion counts. For “all” require an explicit choice of verified subset or rescan on partial coverage.
- [x] Label previous results after failure and offer a precise next action. Check compact editable filters, list and grid, keyboard navigation, long names, Italian and English, light and dark. Keep token details optional.

## Verification

Replayed the video, photo, PDF and follow-up copy sequence in both languages and verified those changes on a real, scoped USB inventory. UI tests also cover stale requests, retry, partial results, keyboard navigation, both themes and long labels.

## Blocked by

- [02 Recheck the file set for each operation](02-selection.md)
- [10 Validate meaning without reparsing the whole sentence](10-meaning.md)
