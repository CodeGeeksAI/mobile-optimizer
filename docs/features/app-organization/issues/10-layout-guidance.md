# 10. Read the arrangement and guide manual changes

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#launcher-support) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 2, 4, 11, 12, 17, 18

## What to build

Compare observed folders with a proposal and follow manual placement instructions appropriate to the active launcher.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Partial observations can look like complete layouts and lead to destructive assumptions.

## Acceptance criteria

- [ ] Use available structured observations with the owner navigating manually. Identify the selected view and record observed pages, grid, folders and positions with explicit gaps.
- [ ] Map icons to eligible entries conservatively. Show current versus proposed placement, preserve observable folders by default and honor locks during a fresh arrangement.
- [ ] Map a group to a supported category or folder. When mapping is impossible explain the limitation and show a useful manual checklist. Never claim a manual step succeeded without evidence.
- [ ] Test unreadable pages, duplicate labels, Home-only mode, a non-folder drawer and a launcher change. Keep proposals usable with no layout, no input events and no invented positions.

## Blocked by

- [05 Edit pages, folders and locked placements](05-visual-editor.md)
- [09 Show available launcher features](09-launcher-capabilities.md)
