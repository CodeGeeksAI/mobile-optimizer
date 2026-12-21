# 05. Stop requests and discard obsolete answers

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 4, 5, 27](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner sees immediate progress and can stop a request without losing the last
useful view.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Asynchronous UI and provider responses need coordinated cancellation and stale state
handling.

## Acceptance criteria

- [ ] Show interpretation, scan and preparation progress before slow work completes.
      Announce state changes accessibly, including when a request starts in Overview.
- [ ] Allow typing while busy. Stop or supersede a request and discard late updates
      after a newer request, a phone switch or incompatible manual edits.
- [ ] Keep the previous view, selection and filters on cancellation, provider failure or
      malformed and oversized input. Offer a localized next action.
- [ ] Use delayed responses to verify no stale state or cross-phone answer appears.
      Never report a running file operation as safely cancelled until its engine
      acknowledges the interruption.

## Blocked by

None (can start immediately).
