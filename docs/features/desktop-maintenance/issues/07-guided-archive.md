# 07. Review a photo and video archive by year

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#device-details-storage-and-guided-archiving) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can choose media, see annual totals and then copy or move the exact reviewed set from Files.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

A guided archive must reconcile distinct date and source rules across Offload and selected transfers.

## Acceptance criteria

- [x] Expose DCIM, Pictures and Movies as the initial source scope, editable source folders, media type, exclusive cutoff year and minimum size. Include chat media only when the chosen source includes it.
- [x] Match the shared Offload rules for eligibility and date assignment. Show annual counts, bytes and comparison bars, explain incomplete coverage and count overlapping sources once.
- [x] Offer copy or move separately. Preview paths using the selected layout and shared duplicate setting. Preserve verification, interruption handling and actual per-file outcomes.
- [x] Compare host and desktop fixtures for a date in the name, modification fallback, a cutoff boundary, duplicate roots, an unreadable folder and an identical renamed file.

## Verification

- 47 synthetic Python tests passed for guided archives and Offload. Both
  workflows agreed on yearly counts, sizes and planned paths. Tests covered
  incomplete folders, overlapping roots, chat scope, the cutoff, date fallback
  and renamed copies with search on and off.
- The Rust bridge test validated the active phone and annual totals.
  TypeScript and 26 focused desktop tests passed for Files, archive and
  transfers, including keyboard use, uncertain images, changed filters,
  actual verified paths and interrupted work.
- Integrated visual checks used three synthetic years at 900 × 600 in both
  languages and themes. No physical phone, customer data or NAS was used.

## Blocked by

- [02 Apply the shared search setting to Offload](02-offload-search.md)
- [06 Choose folder organization without an extra prompt](06-folder-organization.md)
