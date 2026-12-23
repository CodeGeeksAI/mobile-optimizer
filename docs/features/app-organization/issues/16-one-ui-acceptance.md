# 16. Verify and gate One UI automation

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#launcher-support) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 2, 17, 20–26

## What to build

Establish whether one exact One UI configuration supports reversible automatic changes and expose only capabilities proved on hardware.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

A live exception to the input restriction requires explicit review and independent recovery evidence.

## Acceptance criteria

- [ ] Review the study and simulation results first. If safe observation, interruption detection or recovery is infeasible, record guidance-only status and stop. Missing hardware or authorization remains blocked.
- [ ] Prefer a supported interface. Before any gesture trial require separate approval for a narrowly bounded exception, a PR title disclosing the weakened invariant, updated contract and safeguards with negative tests. No unlock, raw command or general input interface.
- [ ] Use only an authorized disposable test layout and a gated candidate build. Compare the packaged desktop and plugin on the exact launcher, version, mode and view. Require explicit plan approval. Exercise normal moves, interruption, resume, restoration and an unchanged Home.
- [ ] Record redacted pass, fail or blocked evidence. Enable only configurations with verified round trips and interruption handling. Leave all others guidance-only. Verify that unknown versions, changed state and unapproved operations remain blocked.

## Blocked by

- [15 Recover an interrupted simulation](15-resume-restore.md)
