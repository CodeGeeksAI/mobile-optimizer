# 09. Compose common offline requests

**Status:** done

[Specification](../spec.md) · [User stories 7, 8, 9, 13, 14, 17](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can combine verbs, file criteria and qualifiers in everyday Italian or
English even offline.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Compositional parsing must preserve every qualifying term without fuzzy guesses
about risky actions.

## Acceptance criteria

- [x] Handle common inflections, pronouns, articles, accents, benign typos and word
      order. Compose show, select, filter, total and prepare with source, format, date,
      limits and byte units.
- [x] Exercise recent photos, video size thresholds, WhatsApp totals, screenshots, PDFs
      and a 2024 photo move. Keep quoted names local and respect exclusions and
      negation.
- [x] A missing destination remains unresolved. Never discard unknown words that change
      scope or action. Clarify contradictory or uncertain units, dates and verbs.
- [x] Assert zero provider calls on supported phrases and the same visible criteria and
      approval boundaries across plugin and desktop.

## Verification

- [CLI examples](../../../../plugins/mobile-optimizer/tests/test_offline_language.py)
  fail on any provider call. Both provider settings exercise the same Italian and
  English requests.
- [Bridge checks](../../../../desktop/src-tauri/src/assistant.rs) preserve criteria
  and destination aliases. [Desktop tests](../../../../desktop/tests/goals.test.tsx)
  measure the simulated WhatsApp files, preserve the current view and marks, and
  stage a 2024 move without starting a transfer.
- Named destination resolution and automatic review are covered by
  [17](17-destinations.md) and [18](18-move.md).

## Blocked by

- [03 Separate identifiable photos from other images](03-photos.md)
- [07 Resolve ambiguous references before review](07-clarify.md)
