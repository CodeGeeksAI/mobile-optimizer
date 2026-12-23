# 09. Show available launcher features

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#launcher-support) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 2, 4, 17

## What to build

See the capabilities of the current launcher and version for the drawer and Home independently.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

The task maps read-only observations to an explicit capability table and localized states.

## Acceptance criteria

- [ ] Identify the active launcher and version. Report read, guidance, apply and restore support separately by view. Use a catalog with explicit unverified states and evidence per configuration.
- [ ] Keep unknown versions and launchers guidance-only. Show why a capability is unavailable. Home-only mode requires an explicit target choice before Home planning.
- [ ] Refresh on reconnect and launcher change. Never derive support from manufacturer alone or mark a synthetic test configuration as verified.
- [ ] Check known, unknown, changed and Home-only configurations in the plugin and desktop with synthetic reports.

## Blocked by

- [01 Find eligible personal app icons](01-eligible-icons.md)
