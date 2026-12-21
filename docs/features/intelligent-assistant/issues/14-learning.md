# 14. Reuse explicitly taught interpretations offline

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 21, 22, 23, 25, 26](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner teaches a phrase once and reuses its meaning offline against current phone
data.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

An incorrect shortcut could silently broaden an operation. Learning and execution
have distinct authority.

## Acceptance criteria

- [ ] Offer to remember a displayed meaning only after explicit confirmation or
      correction. Never infer learning from silence, provider confidence, viewing
      results or executing an operation.
- [ ] Store a local inspectable pattern and validated intent with safe typed parameters.
      Omit private values, paths, files, answers, conversation text, resolved
      destinations and approvals. Refuse unsafe patterns.
- [ ] Teach a novel phrase, change the available files, disconnect the provider and
      repeat it. Verify fresh results, zero provider calls and a new preview for any
      operation. Test both interfaces.
- [ ] Check negation, value and unit changes, conflicting patterns, stale capabilities
      and a different phone. Clarify or reinterpret uncertainty. Allow edit, disable and
      forget. Temporary chats leave no lasting rules.

## Blocked by

- [09 Compose common offline requests](09-language.md)
- [11 Check provider proposals against the request](11-validation.md)
- [13 Revisit bounded per-phone history](13-memory.md)
