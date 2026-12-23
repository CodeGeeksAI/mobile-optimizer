# 21. Review background cleanup and app compilation

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#performance-and-health) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can close cached background apps or start profile-based compilation and see measured outcomes.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

A long-running action and a temporary memory change require different feedback and failure handling.

## Acceptance criteria

- [x] Offer each action manually with its own preview and confirmation. Explain cold starts, temporary memory changes, possible warming and the time compilation can take.
- [x] Use the supported engine operations only. Never force-stop active services, change thermal limits or infer that a command completed after disconnection.
- [x] Keep progress visible during compilation. Record each approved action once and automatically repeat relevant readings, including unchanged, worse or missing results.
- [x] Test cancellation before approval, a delayed compile, timeout and partial results. Distinguish observed differences from claims of improvement.

## Verification

- 34 focused Python tests passed with simulated phones, including scoped
  single-use reviews, the original CLI spelling after preview, refusal,
  partial compilation, timeout, lost connection and missing measurements.
- The Rust `actual_plugin_through_native_bridge` test passed for both
  actions using simulated ADB. Only the aggregate comparisons cross the
  bridge. A success line does not count how many apps changed.
- Focused TypeScript checks and 13 desktop tests passed. They cover separate
  reviews, cancellation, progress across views, double clicks, a lost reply,
  worse or unchanged readings, gaps and Activity.
- Physical-device checks remain in ticket 31.

An integrated Chrome smoke check at 900 × 600 in both languages and themes
covered background cleanup and compilation reviews with simulated data.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [19 Inspect memory and CPU in Diagnostics](19-performance.md)
