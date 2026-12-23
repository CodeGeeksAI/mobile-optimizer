# 30. Verify end-to-end parity and visual usability

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#acceptance-scenarios) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

A maintainer can verify the integrated workflows and see any discrepancy between plugin behavior, desktop controls and interpreted requests.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Cross-interface regressions surface when independently delivered flows share one selection, journal or session.

## Acceptance criteria

- [x] Run shared synthetic scenarios through the CLI, host candidates, native bridge and React controls. Compare identities, counts, coverage, outcomes, recovery and journal records. Exercise hostile or malformed inputs and zero provider calls on local paths.
- [x] Verify the transfer performance and review scenarios, all four maintenance areas, operator handover and combined-plan failures. Include a small copy to a deep unrelated tree and a low-space retry. Preserve existing file and assistant regression coverage.
- [x] Check Italian and English, light and dark themes, keyboard order, visible focus, long names, narrow panels and 900 × 600. Inspect the new sidebar, progress and accessible text equivalents for charts. Record redacted evidence and unresolved issues.
- [x] Verify command guides, generated Codex resources, both language editions and packaged engine parity. Record actual automated checks separately from untested hardware behavior. Do not mark the next ticket complete.

## Verification

- The [coverage matrix](../matrix.md#current-coverage) links the shared
  scenarios and their entry points. Two outdated assumptions in the
  [comparison](../../../../desktop/compare_engines.py) surfaced during replay.
  A paused copy can have a timing entry before publishing any file. An
  uncertain image requires an individual mark before moving it.
- 53 focused Python checks passed, including a low-space pause and retry
  with no destination walk, interrupted plan steps, operator handover and
  rejection of forged requests. The native `actual_plugin_through_native_bridge`
  test passed with simulated ADB. Another 34 React tests covered analysis,
  plans, customer changes, archives, progress, timings and History.
- Headless Chrome with simulated IPC exercised English and Italian in
  light and dark themes at 900 × 600. Keyboard checks covered the sidebar,
  visible focus and action order in the narrow transfer review. Long paths
  wrapped. Progress has a named phase and counts when known. Yearly totals
  and active durations accompany bars. History provides a dated table with
  gaps for missing readings.
- Chrome also used the local conversation resolver to open Apps, a 10 GB
  plan excluding photos and an animation review in all four combinations.
  No provider or apply operation ran on those paths.
- `make codex`, `make validate` and `make check` passed, including 1,349
  Python tests, the command guides, generated resources and both README
  editions. The rebuilt Apple Silicon development app passed the simulated
  launch check. Its Python sources and JSON rules matched the plugin.
  `python3 desktop/compare_engines.py` matched 20,000 identities, partial
  coverage, a seven-byte transfer past a renamed copy 30 folders deep,
  all four maintenance reports, typed and host proposals, recovery and
  journal outcomes in isolated homes.
- `make desktop-check` passed 330 React tests, 39 Rust tests, TypeScript,
  the build and Rust formatting. Vite still warns that the minified
  JavaScript chunk exceeds 500 kB.
- These checks use invented data. USB devices, mounted shares and live
  accounts remain outside this run. See [ticket 31](31-live-acceptance.md).

## Blocked by

- [04 Explain transfer time in Activity](04-transfer-timings.md)
- [07 Review a photo and video archive by year](07-guided-archive.md)
- [10 Choose a storage folder and ranking length](10-storage-scope.md)
- [29 Turn multi-part requests into editable reviews](29-assistant-plans.md)
