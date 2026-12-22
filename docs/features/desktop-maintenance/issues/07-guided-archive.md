# 07. Review a photo and video archive by year

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#device-details-storage-and-guided-archiving) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can choose media, see annual totals and then copy or move the exact reviewed set from Files.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

A guided archive must reconcile distinct date and source rules across Offload and selected transfers.

## Acceptance criteria

- [ ] Expose DCIM, Pictures and Movies as the initial source scope, editable source folders, media type, exclusive cutoff year and minimum size. Include chat media only when the chosen source includes it.
- [ ] Match the shared Offload rules for eligibility and date assignment. Show annual counts, bytes and comparison bars, explain incomplete coverage and count overlapping sources once.
- [ ] Offer copy or move separately. Preview paths using the selected layout and shared duplicate setting. Preserve verification, interruption handling and actual per-file outcomes.
- [ ] Compare host and desktop fixtures for a date in the name, modification fallback, a cutoff boundary, duplicate roots, an unreadable folder and an identical renamed file.

## Blocked by

- [02 Apply the shared search setting to Offload](02-offload-search.md)
- [06 Choose folder organization without an extra prompt](06-folder-organization.md)
