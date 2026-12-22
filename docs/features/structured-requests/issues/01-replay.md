# 01. Capture the reported failures as shared scenarios

**Status:** done

[Specification](../spec.md) · [User stories 15](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Give maintainers a baseline that detects a correct-looking response with the wrong files, scope or side effects.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Reproducing the observed behavior across CLI and React requires independent expected results.

## Acceptance criteria

- [x] Convert the 24 review inputs into a reusable bilingual fixture with independently specified expected action, criteria, ordering, scope and destination semantics. Treat equivalent translated destination kinds consistently.
- [x] Reproduce the seven UI cases in the integration review using synthetic phones and the supported test harness. Record observed and desired outcomes separately. Include storage pending and failed, both tabs, polling, operation change and history.
- [x] Add more than five photos and videos with distinct dates, sizes and misleading metadata. Include uncertain media, PDF and .pdf.jpg, hidden marks, a partial scan and two candidate destinations.
- [x] Freeze a separate set of unseen Italian and English variants for final evaluation. Preserve the baseline and expose gaps without committing permanently failing CI tests or blessing current defects as desired results.

## Verification

The [baseline](../baseline.md) records independent expected outcomes for CLI and UI. The fixture integrity check covers the separate evaluation set.

## Blocked by

None (can start immediately).
