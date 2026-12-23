# 25. Prioritize up to three useful findings

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#progress-and-priorities) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner sees the most relevant findings first, understands the reason for each and can open the full report.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Reproducible priorities must handle overlapping evidence, stale estimates and incomplete checks.

## Acceptance criteria

- [x] Rank in the engine by evidence, likely benefit and risk. Distinguish needs attention, recommended, worth reviewing and optional. Give a clear reason and one supported next step.
- [x] Show at most three suggestions initially with a route to all findings. Reuse report context and preserve the existing screenshot and large-video review paths.
- [x] Tie performance proposals to relevant measurements. Keep manual controls available. Do not promote unknown usage, an isolated CPU spike or missing temperature into a diagnosis.
- [x] Compare deterministic ordering and deduplication in both hosts and desktop with low space, heat, stale cache estimates, idle apps and empty folders. No AI calls, automatic destructive selections or double-counted cache action.

## Verification

- Five Python analysis tests passed. The CLI used by both plugin hosts and
  the desktop stream produced the same ordered findings on a simulated phone.
  The tests cover repeated heat and space warnings, a potentially stale
  cache estimate, idle and protected apps, missing readings, an isolated
  CPU sample and empty folders. The native bridge test passed with fake ADB.
- The ranking uses the existing Health warnings. It suggests checking RAM
  when both readings are below 10% available. The size threshold is 512 MiB
  for the shared app cache estimate or an installed app plus its data,
  excluding cache, with at least 60 days since recorded use. These are
  review thresholds, not predictions of savings or speed.
- TypeScript and 19 analysis and Overview tests passed. Keyboard checks in
  English and Italian, light and dark modes covered expansion, opening
  measured reports and returning without a new scan, provider or approval.
  Three storage suggestion tests and the local Files navigation test passed
  for the existing screenshot and large-video workflows.
- Chrome smoke checks with simulated data at 900 × 600 covered keyboard
  access to the priorities. Physical device verification remains in ticket 31.

## Blocked by

- [24 Run a complete phone analysis from Overview](24-phone-analysis.md)
