# 13. Revisit bounded per-phone history

**Status:** done

[Specification](../spec.md) · [User stories 18, 20, 21, 24](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner asks to return to earlier results without sending a full conversation to a
provider.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

State must remain bounded and scoped to the current phone across restarts and manual
edits.

## Acceptance criteria

- [x] Keep the goal, status and last answer compact with expandable local history.
      Persist only permitted personal conversations, summaries, preferences and
      recoverable work. Include clarifications and failures.
- [x] Limit snapshots to 20 local views per conversation. Retrieve the relevant view by
      reference. Revalidate identities and ask if an exact set cannot be recovered.
      Never restore prior approval.
- [x] Expose at most six relevant exchanges and summaries of three relevant views within
      2,000 context tokens and the overall allowance. Preserve disclosure controls and
      withhold raw prior transcripts.
- [x] Test reopening by choice, switching phones, history off, temporary conversations,
      eviction, manual edits and inspecting or forgetting saved preferences. Keep
      required operation records intact.

## Verification

The local resolver looks up a view number, category or extension in the chosen
conversation. It uses no prior messages or provider tokens. Ambiguous references
show up to three numbered counts. Desktop checks the original phone-bound IDs,
sizes and modification times against the current scan and reapplies the criteria
before changing the display. Searches above 50,000 matches keep their answer and
a prompt to repeat the search instead of saving a partial set.

The conversation, goal, disclosure and transfer tests cover reopening, eviction,
temporary history, changed files, local failures, clarification and forgetting
a saved folder. They use simulated phones and local temporary storage.

## Blocked by

- [06 Replace searches and refine results safely](06-selection.md)
- [10 Control disclosure for each provider request](10-privacy.md)
