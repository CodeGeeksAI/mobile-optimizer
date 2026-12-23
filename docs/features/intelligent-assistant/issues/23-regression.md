# 23. Verify at least 200 bilingual scenarios

**Status:** done

[Specification](../spec.md) · [User stories 4, 6, 9, 22, 26, 28, 34, 36, 38, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Maintainers can replay the reported failures and see whether the complete assistant
remains safe, quick and useful.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

This verification connects the shared behavior introduced with each earlier slice.

## Acceptance criteria

- [x] Collect at least 200 distinct, traceable scenarios across Italian and English.
      Avoid inflating counts by replaying the same case through multiple runners.
- [x] Cover the reported search sequence, typos, conflicts, partial scans, hidden
      selections, stale replies, budget exhaustion, personal data and hostile metadata.
      Add regressions for newly reported failures.
- [x] Compare plugin and desktop effects with fake phones, scripted providers and
      temporary storage. Report time to first feedback, clicks, calls and usage. Check
      local reuse and the configured NAS flow have zero provider traffic.
- [x] Exercise both customer isolation and personal history. Run the existing plugin and
      desktop checks, document reproducible outcomes and list outstanding real-device
      checks separately.

## Verification

See the [regression replay](../regression.md) for the 225 distinct cases,
the measured desktop workflows and the separate hardware checks.

## Blocked by

- [01 Keep the active phone name consistent](01-phone-name.md)
- [15 Adapt results to the current task](15-views.md)
- [16 Investigate phone goals using measured evidence](16-goals.md)
- [19 Stop and resume dependent operations safely](19-resume.md)
- [21 Keep professional shortcuts separate](21-shortcuts.md)
- [22 Archive two phones without mixing clients](22-archive.md)
