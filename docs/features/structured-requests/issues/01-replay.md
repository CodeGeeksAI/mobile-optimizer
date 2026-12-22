# 01. Capture the reported failures as shared scenarios

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 15](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Give maintainers a baseline that detects a correct-looking response with the wrong files, scope or side effects.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Reproducing the observed behavior across CLI and React requires independent expected results.

## Acceptance criteria

- [ ] Convert the 24 review inputs into a reusable bilingual fixture with independently specified expected action, criteria, ordering, scope and destination semantics. Treat equivalent translated destination kinds consistently.
- [ ] Reproduce the seven UI cases in the integration review using synthetic phones and the supported test harness. Record observed and desired outcomes separately. Include storage pending and failed, both tabs, polling, operation change and history.
- [ ] Add more than five photos and videos with distinct dates, sizes and misleading metadata. Include uncertain media, PDF and .pdf.jpg, hidden marks, a partial scan and two candidate destinations.
- [ ] Freeze a separate set of unseen Italian and English variants for final evaluation. Preserve the baseline and expose gaps without committing permanently failing CI tests or blessing current defects as desired results.

## Blocked by

None (can start immediately).
