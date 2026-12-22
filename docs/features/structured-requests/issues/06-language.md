# 06. Compose common requests offline in either word order

**Status:** done

[Specification](../spec.md) · [User stories 2, 3, 5](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Let people ask for a file search or copy using ordinary variations without memorizing a template.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Composition needs broad bilingual regression coverage without duplicating whole sentence patterns.

## Acceptance criteria

- [x] Extract action, scope, source, type, extension, ranking, dates, size and destination independently of word order. Preserve existing file semantics for camera, chat, images, photos and screenshots.
- [x] Run both positions of “sul PC” and “sul disco di rete”, number words, polite forms and English equivalents. Verify the November 2026 interval, the latest two recordings by capture time, the five largest images and correct final PDF extensions.
- [x] Distinguish ranking by space from explaining capacity. Keep constraints such as exclusions, inclusive dates and strict size comparisons. Treat conflicting quantities, unsupported content searches and missing values as distinct outcomes.
- [x] Return separate reasons for incomplete, incompatible, unfamiliar and unrelated requests. Ensure all agreed common commands require zero provider calls. No personal alias, mount, path or full example sentence may be a special case.

## Verification

The same 24 review inputs passed offline and with either Codex or Claude
selected. None triggered a provider call. Tests also cover contradictory
dates, reserved qualifiers, generic destinations and multi-word aliases.
The [evaluation](../evaluation.md) reports the eight held-out inputs separately.

## Blocked by

- [04 Accept a structured request from the current host](04-contract.md)
