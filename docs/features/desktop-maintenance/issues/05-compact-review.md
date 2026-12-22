# 05. Show where files go before Copy or Move

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../transfer-review.md#compact-review) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

The owner can identify the source, planned destination and effect on originals in the existing narrow review panel.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The visible wording depends on exact eligibility, selection scope and coverage across several entry points.

## Acceptance criteria

- [ ] Show the active phone and source together, the alias beside the destination, and the engine's planned folder including year/month. Identify one file directly. Summarize multiple folders with all path pairs in Details.
- [ ] Use one short consequence and a confirmation verb with the eligible count. Keep Edit and Cancel. Hide redundant headings, zero omissions, adequate capacity, serial and size in the ordinary view. Disambiguate identical phone names when needed.
- [ ] Explain uncertain and manually excluded items separately. Offer inspection and rescan for partial coverage. For “all”, require a deliberate subset choice or rescan before confirmation.
- [ ] Cover one eligible file plus one uncertain item on a partial scan, zero eligible files, long paths, stale plans, insufficient space, collisions and verified reuse. Preserve a clear move warning and show the actual result path.
- [ ] Exercise manual, assistant, combined and resumed reviews. Replace obsolete literal assertions with checks for identity, scope, consequence and the single explicit approval.

## Blocked by

None. This ticket can start immediately.
