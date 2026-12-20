# 10. Play media and read PDFs on demand

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 14](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can play a video or audio clip and read a PDF directly from the selected
preview without transferring the whole library.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

Local viewers must coordinate loading, unsupported media and disposal of transient
resources.

## Acceptance criteria

- [ ] Retrieve only requested content through the local engine and present video and
      audio playback, PDF page navigation and file details. Keep source files unchanged.
- [ ] Pause and release the old preview on navigation, disconnect or phone switch.
      Respect the per-phone cache policy, with no silent external uploads or execution
      of downloaded content.
- [ ] Keep file details, browsing and selection usable for unsupported formats,
      unreadable items and interrupted reads. Explain what could not be previewed.
- [ ] Demonstrate playback, PDF navigation, cancellation and fallback with invented
      valid and invalid samples. Check that viewing alone issues no file operation.

## Blocked by

- [09 Preview photos and control the thumbnail cache](09-photo-previews.md)
