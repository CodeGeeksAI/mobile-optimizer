# 05. Edit pages, folders and locked placements

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#plans-and-preferences) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 2, 11–13

## What to build

Rearrange a draft visually or with the keyboard while keeping selected icons and folders in place.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The same editing rules must hold for partial layouts, nested folders and alternative input methods.

## Acceptance criteria

- [ ] Expose the editor inside Apps with explicit drawer and Home targets. Never select Home on the owner’s behalf. Mark the current arrangement unavailable if it has not been read.
- [ ] Move icons across pages and groups, create or rename folders and lock or unlock a placement. Offer equivalent keyboard controls and a reversible draft edit.
- [ ] Preserve known folders by default. Allow starting fresh while preserving locks. Report a locked conflict or full grid without losing an icon. Use a group view when coordinates are unknown.
- [ ] Check the same draft through the shared engine and desktop. Test long names, visible focus, light and dark themes and both languages at 900 × 600. Editing performs no device action.

## Blocked by

- [03 Group apps locally by purpose](03-local-groups.md)
