# 29. Turn multi-part requests into editable reviews

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#one-goal-across-sections) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can describe a goal, inspect the same proposals as in manual mode and continue with the normal review controls.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Composed goals can span incompatible actions and sensitive data. The interpreter must preserve every exclusion and stay outside authorization.

## Acceptance criteria

- [x] Use local rules or permitted structured interpretations for phone analysis, prioritized advice and combined space plans. Resolve targets and compute figures in the engine. Preserve consent, budgets and local fallback.
- [x] Exercise “Liberami 10 GB senza toccare le foto” and “Why is my phone slow?” with the same scope, gaps and evidence as manual actions. Include unsupported parts explicitly.
- [x] Let a complete request open the relevant review for supported app and performance actions, including eligible recovery. Require clarification for ambiguous apps, resets, targets or irreversible intent.
- [x] A typed yes cannot execute. Reject invented IDs, shell text, changed qualifiers and attempted approvals. Test provider failure, a late answer after manual edits and a customer switch with no state leakage.

## Blocked by

- [16 Explain and confirm a single app reset](16-app-reset.md)
- [17 Restore access to a removed factory app](17-restore-app.md)
- [21 Review background cleanup and app compilation](21-background-and-compile.md)
- [22 Change and restore animation speed](22-animations.md)
- [25 Prioritize up to three useful findings](25-suggestions.md)
- [27 Review and apply chosen space-saving steps](27-plan-execution.md)
- [28 Open maintenance views and answer measured questions](28-assistant-views.md)

## Verification

- 321 focused Python checks passed, including whole-question matching,
  unique local app names, protection checks, recovery receipts, changed
  qualifiers, unavailable providers and consultation limits.
- 16 Rust tests passed for typed local destinations, prohibited provider
  proposals, investigation results and conversation boundaries.
- TypeScript and 24 focused desktop checks passed. The Italian 10 GB
  request used the CLI resolver and simulated phone through the combined
  planner. A photo stayed blocked, a video was editable and unavailable
  app coverage stayed visible. The tests also exercised missing capacity,
  file-only estimates, stale edits, separate confirmation and session changes.
- The [host guide](../../../../plugins/mobile-optimizer/skills/mobile-optimizer/requests.md#editable-plans-and-individual-reviews)
  documents the combined plan and review-only actions. The desktop uses
  local conversation routing. Existing CLI file estimates remain available.
  Hardware acceptance is tracked in ticket 31.
