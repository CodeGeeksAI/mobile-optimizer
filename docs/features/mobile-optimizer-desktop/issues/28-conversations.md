# 28. Resume private conversations per phone

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 43, 44](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can reopen a private conversation for one phone, ask about dated reports
and start a temporary conversation without creating a local transcript.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Persistent conversation state must not transfer approval, private context or stale
facts between phones or sessions.

## Acceptance criteria

- [ ] Save conversations locally by profile and allow review, deletion, history off and
      a temporary session. Keep explicit saved preferences and activity independent.
      Explain the boundary between local deletion and provider retention.
- [ ] Allow questions about prior operations and reports with the phone disconnected.
      Cite the last measurement time and require a new connection for a current value.
      Only share the relevant scope and necessary aggregates.
- [ ] Resume across restarts without restoring an approved action. A late reply for
      another profile or an erased conversation cannot repopulate the active transcript.
- [ ] Restart with two profiles and a temporary conversation. Verify only the intended
      transcript survives, confirmed activity is retained and answers about yesterday
      use the selected profile alone.

## Blocked by

- [21 Reopen dated reports without USB](21-offline-reports.md)
- [25 Turn requests into reversible UI edits](25-text-controls.md)
