# 04. Classify selected names with consent

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#assistant-boundary) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 9, 10

## What to build

Let the owner ask the assistant for better categories after reviewing precisely which app names would leave the computer.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Consent, payload isolation and untrusted model responses cross several execution boundaries.

## Acceptance criteria

- [ ] Show the selected provider and exact proposed disclosure. Let the owner remove names or cancel. Require fresh consent for a changed disclosure. Keep unapproved details out of host chat.
- [ ] Send only reviewed content and request-scoped references. Inspect a fake provider request for excluded names, packages, usage records, identifiers, screenshots and raw interface content.
- [ ] Accept only validated references to eligible entries. Reject repeated or invented entries, instructions to run commands and changes outside the current proposal.
- [ ] Decline, timeout, invalid response or provider change preserves the local draft. Test an accepted proposal and each refusal with no phone changes.

## Blocked by

- [03 Group apps locally by purpose](03-local-groups.md)
