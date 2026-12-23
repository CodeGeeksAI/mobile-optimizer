# 03. Separate identifiable photos from other images

**Status:** done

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

- [x] Use deterministic source and metadata evidence for identifiable photos, camera
      shots, chat photos and screenshots. Explain classification limits and never claim
      recognition of visual content.
- [x] Include identifiable chat photos in all photos. Include screenshots in all images.
      Include audio and video in all media. Exclude technical thumbnails and caches.
- [x] Keep ambiguous images inspectable separately and out of automatic move or deletion
      candidates. Test misleading folders, overlapping categories, downloads and unknown
      dates.
- [x] Check identical matched identities and explanations across plugin and desktop with
      synthetic media.

## Classification rules

Use `photo` for the union of identifiable photos. The supported photo formats
are JPEG, HEIC, HEIF and DNG. The classifier checks the following evidence.

- `camera-photo` requires DCIM/Camera and a camera-style filename or capture
  metadata. A matching folder nested inside Downloads is insufficient.
- `chat-photo` uses known WhatsApp, WhatsApp Business and Telegram image
  collections, including Sent, or a WhatsApp image filename directly under
  its Media folder. A source filter can restrict the app.
- A photo elsewhere needs both a camera-style filename and a capture timestamp
  matched by path, size and modification time.
- Screenshots in recognized collections belong to `image`. A screenshot hint
  elsewhere remains uncertain. Combined photo and screenshot reviews use
  `photo-or-screenshot` so they never expand to unrelated images.

These are file attributes. They cannot establish what an image depicts.
`media` covers images, video and audio. For broad automatic selections
`--review-media` sets uncertain images aside. The owner can browse all
images and mark individual files manually. Date filters and recency ranking
also set aside files with unknown dates.

## Blocked by

None (can start immediately).
