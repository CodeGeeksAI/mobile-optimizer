# 25. Prioritize up to three useful findings

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#progress-and-priorities) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner sees the most relevant findings first, understands the reason for each and can open the full report.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Reproducible priorities must handle overlapping evidence, stale estimates and incomplete checks.

## Acceptance criteria

- [ ] Rank in the engine by evidence, likely benefit and risk. Distinguish needs attention, recommended, worth reviewing and optional. Give a clear reason and one supported next step.
- [ ] Show at most three suggestions initially with a route to all findings. Reuse report context and preserve the existing screenshot and large-video review paths.
- [ ] Tie performance proposals to relevant measurements. Keep manual controls available. Do not promote unknown usage, an isolated CPU spike or missing temperature into a diagnosis.
- [ ] Compare deterministic ordering and deduplication in both hosts and desktop with low space, heat, stale cache estimates, idle apps and empty folders. No AI calls, automatic destructive selections or double-counted cache action.

## Blocked by

- [24 Run a complete phone analysis from Overview](24-phone-analysis.md)
