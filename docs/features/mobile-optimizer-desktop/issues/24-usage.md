# 24. Choose models and inspect AI usage

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 33, 34](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can select a model for future requests and inspect what the last request
shared and consumed.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

The provider reports use different usage conventions and require clear, accessible
presentation without double-counting.

## Acceptance criteria

- [ ] Default to the configured provider's automatic choice. Offer supported candidates
      for manual selection and handle unavailable models without claiming catalog
      entries guarantee access.
- [ ] In a secondary details view show provider, reported model, criteria, data shared
      and available input, output, request and session totals. Preserve the reported
      model of past requests when preferences change.
- [ ] Do not count cumulative updates twice. Mark missing usage unavailable and costs as
      estimates when provided. Keep local-only suggestions distinct from AI usage.
- [ ] Test both provider fixtures with repeated usage events, unavailable cost, a
      rejected model and a change of model between two requests.

## Blocked by

- [23 Ask Claude through a supported connection](23-claude.md)
