# 08. Use compact reviews for deletion and recovery

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#a-common-review-for-every-change) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner sees the same concise decision when deleting files, recovering a copy or restoring an original.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The shared presentation must preserve distinct consent and recovery guarantees for each operation.

## Acceptance criteria

- [x] Apply the transfer review hierarchy to recoverable deletion, permanent deletion, computer recovery and phone restore. Reuse the same pattern for each step in a combined review.
- [x] Show the exact scope, destination or effect, relevant warnings and recovery limits once. Provide one explicit primary action, Edit or return where applicable, and Cancel.
- [x] Keep verified trash as default. Require separate permanent and media approval, recheck targets after edits and refuse overwrite or a changed phone. Preserve single-use restore review.
- [x] Test a missing trash volume, name collision, changed selection, a failed prerequisite and a typed “yes”. No stale approval, silent mode change or accidental execution is allowed.

## Verification

- The existing deletion, recovery, restore and combined engine suites passed
  56 tests. The Rust bridge test `exact_trash_through_bridge` also passed.
- TypeScript, 34 deletion, recovery and transfer tests, and 16 focused
  Goals cases passed. These cover disconnected volumes, collisions, changed
  selection and destination, interrupted transfers, a typed “yes” and
  invalidation of the phone review on disconnect.
- Headless Chrome exercised both deletion modes at 900 × 600 in English
  and Italian, in both themes. The standard trash review fit the 254 px
  panel. Long paths wrapped and keyboard focus reached Details, the media
  checkbox and all actions. Recovery was exercised in component tests.
- All checks used synthetic data. No physical phone or real archive was used.

## Blocked by

None. [05](05-compact-review.md) is complete.
