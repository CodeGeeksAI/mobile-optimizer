# 07. Search by meaningful dates

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 12, 13](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can ask for summer photos or WhatsApp files from a year and see which
evidence determined each match.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Metadata precedence, calendar boundaries and missing evidence can change a future
deletion selection.

## Acceptance criteria

- [ ] Add editable date intervals and explicit date-basis selection to plugin filters
      and the desktop. Accept a specific criterion ahead of category defaults.
- [ ] Use original capture metadata then valid filename dates for camera photos,
      acquisition for screenshots, labeled app file dates for messaging media, download
      dates where available and modification for documents.
- [ ] Separate uncertain or malformed dates. Do not equate file metadata with receipt of
      a message. Show why a result matched and flag unsupported date questions.
- [ ] Check June 1 and August 31 boundaries, dates just outside summer 2024, invalid
      calendar dates, a modified-only photo and a December 2025 photo saved by WhatsApp
      in January 2026.

## Blocked by

- [06 Find files by origin, category, name and size](06-categories.md)
