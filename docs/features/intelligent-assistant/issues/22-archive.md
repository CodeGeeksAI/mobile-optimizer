# 22. Archive two phones without mixing clients

**Status:** done

[Specification](../spec.md) · [User stories 36, 37, 38, 39](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An operator archives two same-model phones to distinct NAS folders with one
confirmation per routine transfer.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Fast archive preparation must survive folder collisions and customer switches.

## Acceptance criteria

- [x] Configure an explicit professional destination and editable folder template using
      date, device label and unique session suffix. Preserve source organization and let
      the operator edit the proposed folder.
- [x] Preview the destination before any folder creation. Avoid existing paths and
      concurrent collisions without silently changing an approved target. Stop for
      review on a changed plan.
- [x] Run the exact Italian sentence twice for different same-model phones. Require one
      click per unambiguous move after submission, zero provider calls and verified
      separate archives.
- [x] Exercise disconnect and insufficient space. Keep the affected originals and
      customer-specific recovery context isolated.

## Verification

- The desktop test submits “spostami tutte le foto sulla nas” in two consecutive
  operator sessions. Two simulated phones report the same model and filenames.
  Each move takes one confirmation and zero provider calls. Both archives retain
  their own bytes and original source paths after the sessions end.
- CLI and desktop tests cover edited labels, changed templates, a racing folder
  creation, insufficient space, USB interruption and replacement of a paused
  job’s folder. A new customer cannot resume the earlier job.
- The automated checks use a temporary destination. Real mounted NAS and
  phone acceptance remains in [ticket 24](24-acceptance.md).

## Blocked by

- [18 Prepare a verified NAS move in one request](18-move.md)
- [20 Isolate and clear operator sessions](20-operator.md)
