# 09. Preview photos and control the thumbnail cache

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 13, 14, 15](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can browse photos in a list or grid, enlarge them and navigate previews
without accidentally marking files.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

The main challenges are interaction fidelity, progressive rendering and keeping
cached personal data segregated.

## Acceptance criteria

- [ ] Use shared file identities and local preview reads. Provide list, thumbnail grid,
      preview pane, zoom and keyboard navigation. Load visible items first and show
      details when an image fails.
- [ ] Opening or moving a preview never creates a selection. Switching views preserves
      the current result and any existing marks. Test with premarked fixture identities
      even if bulk controls ship separately.
- [ ] Discard thumbnails at session end by default. Allow opt-in persistence per phone
      and cache clearing without removing preferences, history, interrupted work or
      trash.
- [ ] Use simulated large collections and two phones. Verify no remote media request, no
      cross-device thumbnail reuse and no cache leak after clearing or temporary use.

## Blocked by

- [03 Switch and name isolated phone profiles](03-phone-profiles.md)
- [05 Browse a large collection progressively](05-file-browser.md)
