# 06. Compose common requests offline in either word order

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 2, 3, 5](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Let people ask for a file search or copy using ordinary variations without memorizing a template.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Composition needs broad bilingual regression coverage without duplicating whole sentence patterns.

## Acceptance criteria

- [ ] Extract action, scope, source, type, extension, ranking, dates, size and destination independently of word order. Preserve existing file semantics for camera, chat, images, photos and screenshots.
- [ ] Run both positions of “sul PC” and “sul disco di rete”, number words, polite forms and English equivalents. Verify the November 2026 interval, the latest two recordings by capture time, the five largest images and correct final PDF extensions.
- [ ] Distinguish ranking by space from explaining capacity. Keep constraints such as exclusions, inclusive dates and strict size comparisons. Treat conflicting quantities, unsupported content searches and missing values as distinct outcomes.
- [ ] Return separate reasons for incomplete, incompatible, unfamiliar and unrelated requests. Ensure all agreed common commands require zero provider calls. No personal alias, mount, path or full example sentence may be a special case.

## Blocked by

- [04 Accept a structured request from the current host](04-contract.md)
