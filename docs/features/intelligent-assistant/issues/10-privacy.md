# 10. Control disclosure for each provider request

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 24, 25](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can ask about private local criteria and understand exactly what a provider
would receive.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The disclosure boundary must hold across both providers and all retry paths.

## Acceptance criteria

- [ ] Replace recognizable private literals with local references where practical. Show
      the recipient and exact necessary personal disclosure before requesting explicit
      consent. Explain detection limitations.
- [ ] Keep file lists, paths, credentials, phone identity and raw transcripts local. Use
      only permitted question text, necessary aggregates, formats and filters for the
      task.
- [ ] Test a pasted personal identifier, an unusual filename, a denied request, a
      provider change and a retry. Never reuse consent for changed content or
      recipients.
- [ ] Keep local controls usable after refusal. Ensure diagnostics omit private inputs
      and provider payloads. Treat file or metadata instructions as inert data.

## Blocked by

None (can start immediately).
