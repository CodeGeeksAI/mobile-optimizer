# 06. Find files by origin, category, name and size

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 10, 11](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can find a screenshot, a WhatsApp video or a large installer using the
same editable criteria from the plugin and the desktop.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

Independent filters and overlapping classifications need careful fixture coverage
but have a bounded read-only surface.

## Acceptance criteria

- [ ] Support combined source, category, name and size filters. Include camera photos,
      screenshots, screen recordings, video, messaging media, downloads, documents,
      audio and APKs.
- [ ] Identify WhatsApp, WhatsApp Business and Telegram media from available evidence
      without asserting a sender or conversation. Support case-insensitive substring and
      exact filename matching.
- [ ] Show the source and criteria in Files. A single file matching multiple categories
      contributes one result and one size. Label uncertain classifications separately.
- [ ] Check matching sets in both hosts and UI for nested roots, misleading names, case
      variants, equal filenames in distinct folders, an exact size boundary and no
      matches.

## Blocked by

- [05 Browse a large collection progressively](05-file-browser.md)
