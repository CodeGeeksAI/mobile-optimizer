# 07. Refine the visible plan through chat

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#assistant-boundary) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 1, 8–10, 12, 13

## What to build

Refine an existing proposal in natural language without losing manual edits, locks or control of disclosure.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Follow-up requests must resolve to the right draft and remain bounded by the owner’s choices.

## Acceptance criteria

- [ ] Demonstrate “Split Finance into Banking and Payments” and “Leave Pocket Ledger where it is” in both languages. Chat and direct controls reflect the same draft.
- [ ] Honor locks and manual placements. Ask for clarification when two entries match or a requested edit would contradict a lock. Support undo of a proposed edit.
- [ ] Resolve known references locally. Apply the disclosure review to any new names sent remotely. Reject stale replies after a phone switch, view switch or newer edit.
- [ ] Test that chat text, including an instruction to apply immediately, cannot approve changes, launch commands or start recovery.

## Blocked by

- [04 Classify selected names with consent](04-name-consent.md)
- [05 Edit pages, folders and locked placements](05-visual-editor.md)
