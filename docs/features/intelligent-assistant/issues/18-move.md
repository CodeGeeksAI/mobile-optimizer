# 18. Prepare a verified NAS move in one request

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 33, 34, 38, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner types “spostami tutte le foto sulla nas” and reaches the exact transfer
review without intermediate choices when all inputs are clear.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Single-click convenience must preserve every existing verification and approval
requirement.

## Acceptance criteria

- [ ] Accept the exact phrase, “sposta tutte le foto sul NAS”, English equivalents and
      date-qualified moves locally. With complete coverage and one configured target
      require zero provider calls and one confirmation click after submission.
- [ ] Show active phone, exact set, count, size, destination, omissions, removal
      consequences and Edit. Require clarification for partial scope, uncertainty or
      ambiguity. No writing or removal during preparation.
- [ ] Only the dedicated control or existing explicit plugin confirmation starts
      execution. Reject chat approval, stale plans, changed criteria, a replaced drive
      or phone. Preserve separate deletion and local trash protections.
- [ ] Verify each identical copy before removing the source even with another filename.
      Preserve originals on mismatch or collision. Report actual outcomes and measured
      space after execution.

## Blocked by

- [08 Answer totals and explain incomplete results](08-totals.md)
- [09 Compose common offline requests](09-language.md)
- [17 Resolve named and mounted destinations](17-destinations.md)
