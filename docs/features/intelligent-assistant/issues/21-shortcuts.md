# 21. Keep professional shortcuts separate

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 22, 23, 36, 39](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An operator can reuse a deliberately saved professional phrase while individual
customer conversations disappear.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Personal and professional learning scopes require explicit observable separation.

## Acceptance criteria

- [ ] Keep customer phrase learning temporary. Persist only an independently saved
      professional shortcut with an inspectable, non-personal template.
- [ ] Prevent literal customer names, phone identifiers, private paths, selections,
      approval data or earlier answers from entering shared rules. Reject ambiguous
      templates.
- [ ] Run the shortcut with a different simulated phone and changed results. Assert zero
      network calls, fresh resolution and review, no transfer without confirmation and
      no prior customer data.
- [ ] Verify that editing, disabling or forgetting a professional rule does not change
      personal rules.

## Blocked by

- [14 Reuse explicitly taught interpretations offline](14-learning.md)
- [20 Isolate and clear operator sessions](20-operator.md)
