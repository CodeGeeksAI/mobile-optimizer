# 18. Prepare a verified NAS move in one request

**Status:** done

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

- [x] Accept the exact phrase, “sposta tutte le foto sul NAS”, English equivalents and
      date-qualified moves locally. With complete coverage and one configured target
      require zero provider calls and one confirmation click after submission.
- [x] Show active phone, exact set, count, size, destination, omissions, removal
      consequences and Edit. Require clarification for partial scope, uncertainty or
      ambiguity. No writing or removal during preparation.
- [x] Only the dedicated control or existing explicit plugin confirmation starts
      execution. Reject chat approval, stale plans, changed criteria, a replaced drive
      or phone. Preserve separate deletion and local trash protections.
- [x] Verify each identical copy before removing the source even with another filename.
      Preserve originals on mismatch or collision. Report actual outcomes and measured
      space after execution.

## Verification

- The desktop tests run the local CLI against a simulated phone and a temporary
  named folder. They exercise one-click confirmation, edits, chat assent,
  cancellation, exclusions, uncertain dates or types and partial coverage.
- The native bridge test follows the Italian request through filtering,
  selection, preview and verified removal. The CLI tests reject stale file
  identities before the first copy and check renamed copies and collisions.
  The offline language tests fail if either provider is called.
- Real hardware acceptance remains in [ticket 24](24-acceptance.md).

## Blocked by

- [08 Answer totals and explain incomplete results](08-totals.md)
- [09 Compose common offline requests](09-language.md)
- [17 Resolve named and mounted destinations](17-destinations.md)
