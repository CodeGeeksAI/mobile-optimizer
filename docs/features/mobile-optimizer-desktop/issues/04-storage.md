# 04. Inspect storage from Overview

**Status:** done

[Specification](../spec.md) · [User stories 7](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can open Storage, understand the biggest contributors and distinguish a
current measurement from older Android estimates.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

This extends an established read-only report into a bounded view with
straightforward arithmetic and rendering checks.

## Acceptance criteria

- [x] Expose timestamped totals, used and free space, categories, large files and heavy
      folders in the existing report and both host workflows.
- [x] Show the same values and units in Storage. Label cached Android categories
      separately from measured file totals. Explain unreadable or missing categories
      without treating them as zero.
- [x] Keep totals in bytes until presentation. Ensure that refreshing does not combine
      old and new measurements, execute changes or invoke a model.
- [x] Compare CLI output and the desktop using captured disk reports, an empty
      collection and missing category information. Check ordering, timestamps and
      refresh errors.

## Blocked by

- [01 Open the desktop app and check the phone](01-phone-overview.md)
