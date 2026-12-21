# 16. Investigate phone goals using measured evidence

**Status:** done

[Specification](../spec.md) · [User stories 10, 29, 30, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner asks how to reclaim space or investigate a slow phone and receives a
bounded, evidence-based proposal.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Multi-step planning requires provenance, safe stop conditions and accurate
interpretation of measurements.

## Acceptance criteria

- [x] For a 20 GB goal excluding photos, run only supported read-only tools. Respect
      exclusions, deduplicate overlaps and state the actual shortfall when the goal
      cannot be met.
- [x] For a slow phone, distinguish observations, possible explanations and unavailable
      checks. Do not invent causes, savings or capabilities. Label estimates with
      method, measured time and coverage.
- [x] Show progress, stop and partial continuation. Permit review and adjustment before
      preparing any operation. A copy alone never counts as reclaimed phone space.
- [x] Test fabricated model figures, limited coverage and unavailable tools against
      local evidence. Preserve useful measured results when the provider fails.

## Evidence

The CLI checks in `test_investigation.py` use simulated Android readings and
exercise both provider configurations without dispatching a request. The desktop
tests in `goals.test.tsx` and `assistantBudget.test.tsx` cover cancellation, explicit
continuation and checking an unmarked proposal against a fresh scan.

The estimate covers recognized video, audio and installer extensions in internal
shared storage. It counts each identity once and stops adding files when the
target is covered. If the local view limit is reached first, the answer separates
the proposed subset from the full eligible total. No hardware run is implied.

## Blocked by

- [08 Answer totals and explain incomplete results](08-totals.md)
- [12 Bound AI work and resume partial answers](12-budget.md)
