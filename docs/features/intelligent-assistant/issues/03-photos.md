# 03. Separate identifiable photos from other images

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 8, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can distinguish “tutte le foto” from “tutte le immagini” before moving any
media.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Origin evidence, overlapping categories and incomplete metadata require careful
classification.

## Acceptance criteria

- [ ] Use deterministic source and metadata evidence for identifiable photos, camera
      shots, chat photos and screenshots. Explain classification limits and never claim
      recognition of visual content.
- [ ] Include identifiable chat photos in all photos. Include screenshots in all images.
      Include audio and video in all media. Exclude technical thumbnails and caches.
- [ ] Keep ambiguous images inspectable separately and out of automatic move or deletion
      candidates. Test misleading folders, overlapping categories, downloads and unknown
      dates.
- [ ] Check identical matched identities and explanations across plugin and desktop with
      synthetic media.

## Blocked by

None (can start immediately).
