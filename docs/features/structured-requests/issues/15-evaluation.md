# 15. Measure interpretation and actual effects across both surfaces

**Status:** done

[Specification](../spec.md) · [User stories 1, 2, 3, 7, 9, 10, 11, 13, 14, 15](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Give reviewers a reproducible comparison between the starting implementation and the proposed one, including failures hidden by plausible text.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

This combines multiple existing suites and verifies the final state across language, channel and billing variants.

## Acceptance criteria

- [x] Keep at least 200 distinct existing scenarios covered. Run the 24 review inputs, seven UI regressions, interruption cases and the frozen bilingual set. Document replay commands and fixture counts without counting translations or additional providers as distinct cases.
- [x] Compare actual ordered file identities, displayed filters and totals, selections, destinations, review contents, permissions, bytes, original retention and activity. Check the same outcome through the CLI host path, desktop with native bridge, local rules and both scripted providers where applicable.
- [x] Break down successful goals, correct clarifications, unsupported requests, wrong outcomes, unnecessary calls, elapsed time to first feedback, clicks and reported usage by route and language. Compare like-for-like against the baseline. Do not equate equal JSON with correct results.
- [x] Require all mandatory examples and safety cases to pass. Block on any dropped condition, unapproved mutation, leaked customer state, remote draft acceptance or unexpected model traffic on agreed offline cases. Add each verified regression to the reusable suite.
- [x] Verify documentation, generated resources, deployment compatibility and paired plugin and desktop versions. Keep test artifacts synthetic and separate live acceptance.

## Verification

See the [evaluation](../evaluation.md) for before-and-after outcomes, independent file identities and timings. The unseen set initially scored 7/8 and now runs as eight regression cases.

## Blocked by

- [03 Show verified progress and uncertain removals in Activity](03-activity.md)
- [12 Answer complex phone goals from measured evidence](12-evidence.md)
- [13 Teach and reuse a meaning without carrying customer data](13-shortcuts.md)
- [14 Keep the answer, filters and files in sync](14-workspace.md)
