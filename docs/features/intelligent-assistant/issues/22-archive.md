# 22. Archive two phones without mixing clients

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 36, 37, 38, 39](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An operator archives two same-model phones to distinct NAS folders with one
confirmation per routine transfer.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Fast archive preparation must survive folder collisions and customer switches.

## Acceptance criteria

- [ ] Configure an explicit professional destination and editable folder template using
      date, device label and unique session suffix. Preserve source organization and let
      the operator edit the proposed folder.
- [ ] Preview the destination before any folder creation. Avoid existing paths and
      concurrent collisions without silently changing an approved target. Stop for
      review on a changed plan.
- [ ] Run the exact Italian sentence twice for different same-model phones. Require one
      click per unambiguous move after submission, zero provider calls and verified
      separate archives.
- [ ] Exercise disconnect and insufficient space. Keep the affected originals and
      customer-specific recovery context isolated.

## Blocked by

- [18 Prepare a verified NAS move in one request](18-move.md)
- [20 Isolate and clear operator sessions](20-operator.md)
