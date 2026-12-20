# 13. Move verified files and measure the result

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 21, 22, 23](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can move an approved selection and see what actually left the phone after
each verified copy.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

A mistaken transition from verified copy to removal can permanently lose personal
files.

## Acceptance criteria

- [ ] Extend the same engine plan with explicit move mode. Show the final selected items
      and explain that already archived identical files may also leave the phone.
      Changing an approved copy to move requires new approval.
- [ ] Require verified identical content and recheck the original before removal through
      the existing guarded path. A name collision, changed source, missing evidence or
      verification failure must retain the original.
- [ ] Expose progress, copied, already archived, retained, missing and removal-refused
      outcomes. Journal the results. Remeasure free space when possible and mark
      unavailable readings honestly.
- [ ] Use a simulated replacement at the same path, a wrong device, disallowed paths, a
      refused removal and a mismatched copy. Verify that only approved unchanged files
      with proven copies can leave the phone.

## Blocked by

- [12 Copy the exact selection to a chosen destination](12-verified-copy.md)
