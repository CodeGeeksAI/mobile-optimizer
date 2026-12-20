# 11. Open measured storage suggestions offline

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 8](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can follow a local suggestion from Overview directly to the files behind
the measured space.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

This is a small rule-driven extension of storage totals and existing category
filters.

## Acceptance criteria

- [ ] Compute suggestions in the shared engine from measured categories and sizes
      without AI. For example, show how much space screenshots occupy and open the
      contributing results.
- [ ] Label incomplete measurements and omit empty suggestions. Distinguish bytes
      occupied from potential recovery. Do not assume a large file is unwanted.
- [ ] Show the same basis in the plugin and desktop. Opening a suggestion cannot select
      for deletion, approve a plan or trigger a provider call.
- [ ] Test with a large video group, overlapping categories, no candidates and an
      unreadable collection while the provider is unavailable.

## Blocked by

- [04 Inspect storage from Overview](04-storage.md)
- [06 Find files by origin, category, name and size](06-categories.md)
