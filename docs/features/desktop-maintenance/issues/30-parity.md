# 30. Verify end-to-end parity and visual usability

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#acceptance-scenarios) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

A maintainer can verify the integrated workflows and see any discrepancy between plugin behavior, desktop controls and interpreted requests.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Cross-interface regressions surface when independently delivered flows share one selection, journal or session.

## Acceptance criteria

- [ ] Run shared synthetic scenarios through the CLI, host candidates, native bridge and React controls. Compare identities, counts, coverage, outcomes, recovery and journal records. Exercise hostile or malformed inputs and zero provider calls on local paths.
- [ ] Verify the transfer performance and review scenarios, all four maintenance areas, operator handover and combined-plan failures. Include a small copy to a deep unrelated tree and a low-space retry. Preserve existing file and assistant regression coverage.
- [ ] Check Italian and English, light and dark themes, keyboard order, visible focus, long names, narrow panels and 900 × 600. Inspect the new sidebar, progress and accessible text equivalents for charts. Record redacted evidence and unresolved issues.
- [ ] Verify command guides, generated Codex resources, both language editions and packaged engine parity. Record actual automated checks separately from untested hardware behavior. Do not mark the next ticket complete.

## Blocked by

- [04 Explain transfer time in Activity](04-transfer-timings.md)
- [07 Review a photo and video archive by year](07-guided-archive.md)
- [10 Choose a storage folder and ranking length](10-storage-scope.md)
- [29 Turn multi-part requests into editable reviews](29-assistant-plans.md)
