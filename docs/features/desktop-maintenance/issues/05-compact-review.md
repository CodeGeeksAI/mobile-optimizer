# 05. Show where files go before Copy or Move

**Status:** done

[Specification](../spec.md) · [Requirements](../transfer-review.md#compact-review) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

The owner can identify the source, planned destination and effect on originals in the existing narrow review panel.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The visible wording depends on exact eligibility, selection scope and coverage across several entry points.

## Acceptance criteria

- [x] Show the active phone and source together, the alias beside the destination, and the engine's planned folder including year/month. Identify one file directly. Summarize multiple folders with all path pairs in Details.
- [x] Use one short consequence and a confirmation verb with the eligible count. Keep Edit and Cancel. Hide redundant headings, zero omissions, adequate capacity, serial and size in the ordinary view. Disambiguate identical phone names when needed.
- [x] Explain uncertain and manually excluded items separately. Offer inspection and rescan for partial coverage. For “all”, require a deliberate subset choice or rescan before confirmation.
- [x] Cover one eligible file plus one uncertain item on a partial scan, zero eligible files, long paths, stale plans, insufficient space, collisions and verified reuse. Preserve a clear move warning and show the actual result path.
- [x] Exercise manual, assistant, combined and resumed reviews. Replace obsolete literal assertions with checks for identity, scope, consequence and the single explicit approval.

## Verification

- TypeScript passed. The Files, Transfer and Goals suites covered 150
  synthetic cases. The one ambiguous operator-folder assertion now checks
  the visible route and passed on rerun. The 18 transfer tests also passed
  after refining path wrapping.
- Headless Chrome exercised the compact panel at 900 × 600 in English and
  Italian, in both themes. The ordinary review fit the 254 px panel.
  Long paths wrapped without horizontal overflow. Tab reached the actions
  with visible focus and Enter opened inspection and Details.
- No physical phone, real archive or customer session was used.

## Blocked by

None. This ticket can start immediately.
