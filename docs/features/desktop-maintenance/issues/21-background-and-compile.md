# 21. Review background cleanup and app compilation

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#performance-and-health) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can close cached background apps or start profile-based compilation and see measured outcomes.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

A long-running action and a temporary memory change require different feedback and failure handling.

## Acceptance criteria

- [ ] Offer each action manually with its own preview and confirmation. Explain cold starts, temporary memory changes, possible warming and the time compilation can take.
- [ ] Use the supported engine operations only. Never force-stop active services, change thermal limits or infer that a command completed after disconnection.
- [ ] Keep progress visible during compilation. Record each approved action once and automatically repeat relevant readings, including unchanged, worse or missing results.
- [ ] Test cancellation before approval, a delayed compile, timeout and partial results. Distinguish observed differences from claims of improvement.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [19 Inspect memory and CPU in Diagnostics](19-performance.md)
