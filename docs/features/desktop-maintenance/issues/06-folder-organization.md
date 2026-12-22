# 06. Choose folder organization without an extra prompt

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../transfer-review.md#folder-organization) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can save a layout per phone and destination or change it for one transfer and inspect the resulting paths.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Layout changes affect destination binding, overlapping targets and safe resumption of existing transfers.

## Acceptance criteria

- [ ] Support year/month for ordinary images and videos by default, the original relative folder tree, or a flat destination. Keep other files at the root in the default layout.
- [ ] Show the preference in Settings and a one-time change under Edit. The plugin calculates every path for manual and typed requests. A one-time choice leaves the saved preference intact.
- [ ] Retain existing date assignment for ordinary transfers. Keep professional templates and session isolation independent of personal layouts. Reject paths escaping the chosen root.
- [ ] Change layouts after preview and require a fresh review. Test two different same-name files, nested folders, same-content files with search off, a switched volume and interrupted work. Never overwrite.

## Blocked by

- [01 Skip recursive searches by default for Copy and Move](01-duplicate-search.md)
- [05 Show where files go before Copy or Move](05-compact-review.md)
