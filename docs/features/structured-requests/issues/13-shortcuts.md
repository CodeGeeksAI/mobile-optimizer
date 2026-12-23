# 13. Teach and reuse a meaning without carrying customer data

**Status:** done

[Specification](../spec.md) · [User stories 3, 12, 13](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Let an owner or operator explicitly save a useful interpretation and apply it locally to fresh files.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

A saved rule must remain useful without preserving private context or bypassing today's safeguards.

## Acceptance criteria

- [x] Offer a review of a confirmed or corrected meaning with typed parameters. Saving is separate from applying a filter or confirming a transfer. Never learn from success, silence or a temporary conversation.
- [x] Reuse an eligible taught phrase with zero provider calls. Inspect, edit, disable and forget it. Preserve supported legacy entries and skip incompatible or unsafe entries with an explanation.
- [x] On reuse recompute identities, check negations, scope, units, capability and destination registrations. Test an edited phrase, an expired binding and an ambiguous alias. Do not store file identities, raw transcripts, private literals, resolved paths or approvals.
- [x] Separate owner profiles and deliberately saved non-personal professional shortcuts. End one client session, start another in the same process, and repeat after an interrupted shutdown. Verify that only approved professional shortcuts remain available with fresh results.
- [x] Demonstrate the same behavior in the plugin and desktop settings. Protect unrelated personal history, recovery records and delivered archives.

## Verification

Tested separate review and explicit saving, masked meanings, edit, disable and forget, and fresh destination checks. Operator tests cover two sessions, interrupted startup, saved professional phrases and separation from personal settings.

## Blocked by

- [11 Interpret an unfamiliar file description inside a transfer](11-assisted-copy.md)
