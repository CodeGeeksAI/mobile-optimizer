# 11. Check provider proposals against the request

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 14, 25, 26, 27, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

A connected assistant can propose a supported next step while the engine rejects
plausible but incorrect commands.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

This boundary prevents a provider from changing the meaning of an operation or
bypassing local authority.

## Acceptance criteria

- [ ] Route unresolved relevant requests to the configured provider only when permitted.
      Constrain output to installed capabilities and validate shape, semantics, live
      device, revision, requested units, qualifiers, exclusions and scope.
- [ ] Script an image proposal for “seleziona i video più grandi di 1 GB”. Reject it
      without marks or review. Test dropped filters, arbitrary commands and malicious
      metadata.
- [ ] Use localized clarification or supported offline alternatives on mismatch, invalid
      response, unavailable account, denial or network error. Keep previous valid work
      and billing unchanged.
- [ ] Render measured facts from local results and reject unsupported model figures.
      Verify neither provider can approve a plan or send a command through the bridge.

## Blocked by

- [04 Offer only available phone actions](04-help.md)
- [05 Stop requests and discard obsolete answers](05-progress.md)
- [07 Resolve ambiguous references before review](07-clarify.md)
- [10 Control disclosure for each provider request](10-privacy.md)
