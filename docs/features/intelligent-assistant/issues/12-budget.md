# 12. Bound AI work and resume partial answers

**Status:** done

[Specification](../spec.md) · [User stories 27, 28, 29](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can inspect usage and continue an incomplete investigation without starting
over.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Budget accounting spans retries, elapsed time and differing provider usage reports.

## Acceptance criteria

- [x] Default to 10,000 total tokens including context and attempts, at most three calls
      with one correction, ten local consultations and 60 seconds cumulative provider
      wait. Make the token limit configurable.
- [x] Reserve estimated usage when exact counts are unavailable. Bound each call where
      supported. Exclude ongoing phone scans and transfers from the AI timeout. Never
      silently loop or change billing.
- [x] At each limit show completed work, remaining checks, reason and an explicit
      Continue option. Revalidate before restarting with a renewed budget.
- [x] Keep details expandable. Show provider, model, call count, time, data disclosed
      and request/session totals. Distinguish zero local usage, estimates and absent
      provider counts. Use scripted limits and a controlled clock.

## Verification

Scripted provider streams and a controlled clock cover reservation, actual usage,
truncation, retries, correction consent and deadlines. Desktop tests cover explicit
continuation, changed measurements, configuration and request/session totals.
The ChatGPT plan uses an estimated local limit on visible output. Actual provider
usage may be higher. The two API routes also request explicit output caps.

## Blocked by

- [11 Check provider proposals against the request](11-validation.md)
