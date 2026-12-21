# 16. Investigate phone goals using measured evidence

**Status:** ready-for-agent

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

- [ ] For a 20 GB goal excluding photos, run only supported read-only tools. Respect
      exclusions, deduplicate overlaps and state the actual shortfall when the goal
      cannot be met.
- [ ] For a slow phone, distinguish observations, possible explanations and unavailable
      checks. Do not invent causes, savings or capabilities. Label estimates with
      method, measured time and coverage.
- [ ] Show progress, stop and partial continuation. Permit review and adjustment before
      preparing any operation. A copy alone never counts as reclaimed phone space.
- [ ] Test fabricated model figures, limited coverage and unavailable tools against
      local evidence. Preserve useful measured results when the provider fails.

## Blocked by

- [08 Answer totals and explain incomplete results](08-totals.md)
- [12 Bound AI work and resume partial answers](12-budget.md)
