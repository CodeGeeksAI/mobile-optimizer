# 02. Apply the shared search setting to Offload

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../transfer-performance.md#shared-setting) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

A person archiving media through either plugin host gets the same duplicate policy as a desktop transfer, including when keeping originals.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The older media workflow has separate planning and execution searches and different collision handling.

## Acceptance criteria

- [ ] Use the same stored setting in Offload planning and execution. Keep the reviewed policy stable through confirmation. Do not silently reinterpret older plans.
- [ ] With search off, walk no destination directories for duplicate discovery, including while preparing the annual summary. Omit an unmeasured same-size hint. Continue scanning requested sources.
- [ ] Verify existing exact targets, refuse conflicting content without overwrite and reuse renamed matches only when search is on. Keep the actual verified location in the per-file outcome.
- [ ] Exercise both removal and copy-only modes, renamed files, equal sizes with different bytes, failed copies, unexpected path changes and operator isolation. No removal on failed verification or dry run.

## Blocked by

- [01 Skip recursive searches by default for Copy and Move](01-duplicate-search.md)
