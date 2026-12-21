# 15. Adapt results to the current task

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 20, 31, 32](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner sees results in an appropriate existing view with a few relevant next
actions.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Presentation should remain predictable as the available capability set grows.

## Acceptance criteria

- [ ] Show recent photos in a grid, PDFs in a dated list and large videos ordered by
      size. Offer measured comparison charts or diagnostic cards only where supported.
- [ ] Respect deliberate layout choices, preserve selection across layout changes and
      keep filters editable. Never evaluate model-generated UI or code.
- [ ] Offer up to three locally derived suggestions. Exclude destructive, unavailable or
      unsupported actions. Assert no model call to generate suggestions.
- [ ] Verify both languages, narrow windows and keyboard access. A user can reach the
      answer without opening usage or history panels.

## Blocked by

- [04 Offer only available phone actions](04-help.md)
- [08 Answer totals and explain incomplete results](08-totals.md)
