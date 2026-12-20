# 05. Browse a large collection progressively

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 9](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can open Files and start browsing while a large phone inventory is still
loading.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Progress, cancellation and partial evidence need a compatible contract across the
scanner, CLI and desktop.

## Acceptance criteria

- [ ] Publish progressive read-only results and a distinct final report through the
      engine. Preserve legacy report output and machine-readable error handling.
- [ ] Cover accessible shared collections including downloads and chat media. Exclude
      technical thumbnails, cache and private app areas. Show the sources searched and
      partial coverage.
- [ ] Keep list navigation responsive, allow cancellation and discard late updates after
      a new scan. Make a failed or incomplete scan distinguishable from an empty
      successful scan.
- [ ] With 20,000 simulated files and one unreadable source, show usable rows before
      completion, preserve the gap at the end and check stable counts and identities
      across the plugin and UI.

## Blocked by

- [01 Open the desktop app and check the phone](01-phone-overview.md)
