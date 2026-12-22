# 08. Use compact reviews for deletion and recovery

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#a-common-review-for-every-change) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner sees the same concise decision when deleting files, recovering a copy or restoring an original.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The shared presentation must preserve distinct consent and recovery guarantees for each operation.

## Acceptance criteria

- [ ] Apply the transfer review hierarchy to recoverable deletion, permanent deletion, computer recovery and phone restore. Reuse the same pattern for each step in a combined review.
- [ ] Show the exact scope, destination or effect, relevant warnings and recovery limits once. Provide one explicit primary action, Edit or return where applicable, and Cancel.
- [ ] Keep verified trash as default. Require separate permanent and media approval, recheck targets after edits and refuse overwrite or a changed phone. Preserve single-use restore review.
- [ ] Test a missing trash volume, name collision, changed selection, a failed prerequisite and a typed “yes”. No stale approval, silent mode change or accidental execution is allowed.

## Blocked by

- [05 Show where files go before Copy or Move](05-compact-review.md)
