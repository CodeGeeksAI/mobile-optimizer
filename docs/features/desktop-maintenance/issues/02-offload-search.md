# 02. Apply the shared search setting to Offload

**Status:** done

[Specification](../spec.md) · [Requirements](../transfer-performance.md#shared-setting) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

A person archiving media through either plugin host gets the same duplicate policy as a desktop transfer, including when keeping originals.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The older media workflow has separate planning and execution searches and different collision handling.

## Acceptance criteria

- [x] Use the same stored setting in Offload planning and execution. Keep the reviewed policy stable through confirmation. Do not silently reinterpret older plans.
- [x] With search off, walk no destination directories for duplicate discovery, including while preparing the annual summary. Omit an unmeasured same-size hint. Continue scanning requested sources.
- [x] Verify existing exact targets, refuse conflicting content without overwrite and reuse renamed matches only when search is on. Keep the actual verified location in the per-file outcome.
- [x] Exercise both removal and copy-only modes, renamed files, equal sizes with different bytes, failed copies, unexpected path changes and operator isolation. No removal on failed verification or dry run.

## Verification

- 135 focused plugin tests passed across Offload, transfers, assisted
  transfers, operator sessions and restore. Ruff checks passed.
- A simulated 30-level archive saw zero recursive walks with search off
  and one each in planning and confirmed execution with search on. Both
  copy-only and removal runs retained their reviewed choice. The CLI
  kept distinct plans when the preference changed between reviews.
- Tests exercised full volumes, conflicting targets, competing writes,
  failed copies, changed sources and archives, customer isolation and
  actual per-file paths. No physical phone or mounted share was used.
- Each selected public source is hashed once during planning. Older
  Offload plans lack the source proof, volume identity and search choice,
  so the engine requests a fresh review.

## Blocked by

- [01 Skip recursive searches by default for Copy and Move](01-duplicate-search.md)
