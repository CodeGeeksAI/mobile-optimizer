# 12. Manage recoverable layout history

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#approval-and-recovery) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 21, 25

## What to build

Browse local snapshots and see whether an earlier arrangement could be restored on the selected phone.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Retention spans phone identity, favorite status and incomplete recovery records.

## Acceptance criteria

- [ ] Capture observed layout metadata per phone, profile, launcher version and view. Distinguish partial records from complete snapshots and saved proposals. Show capture time and compatibility.
- [ ] Allow naming, favoriting, unfavoriting and deletion. Keep the latest ten layouts per phone plus older favorites and records needed for unresolved recovery.
- [ ] Protect recovery records against explicit deletion and rotation until resolution. Omit screenshots and raw interface data. Keep disconnected history readable without allowing changes to the phone.
- [ ] Test rotation past ten, an old favorite, a pending recovery and a second phone. Demonstrate restore eligibility without enabling live execution.

## Blocked by

- [10 Read the arrangement and guide manual changes](10-layout-guidance.md)
