# 12. Bound AI work and resume partial answers

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 27, 28, 29](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can inspect usage and continue an incomplete investigation without starting
over.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Budget accounting spans retries, elapsed time and differing provider usage reports.

## Acceptance criteria

- [ ] Default to 10,000 total tokens including context and attempts, at most three calls
      with one correction, ten local consultations and 60 seconds cumulative provider
      wait. Make the token limit configurable.
- [ ] Reserve estimated usage when exact counts are unavailable. Bound each call where
      supported. Exclude ongoing phone scans and transfers from the AI timeout. Never
      silently loop or change billing.
- [ ] At each limit show completed work, remaining checks, reason and an explicit
      Continue option. Revalidate before restarting with a renewed budget.
- [ ] Keep details expandable. Show provider, model, call count, time, data disclosed
      and request/session totals. Distinguish zero local usage, estimates and absent
      provider counts. Use scripted limits and a controlled clock.

## Blocked by

- [11 Check provider proposals against the request](11-validation.md)
