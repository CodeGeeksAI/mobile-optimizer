# 05. Route one turn consistently across tabs and history

**Status:** done

[Specification](../spec.md) · [User stories 5, 6, 7](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Keep a request about today's files independent of the current tab, the historical measurements and unrelated background refreshes.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Turn identity must hold across concurrent updates and multiple distinct kinds of evidence.

## Acceptance criteria

- [x] Use one engine decision for file totals, current capacity, dated capacity and activity. Test the ISO date video example, the last five videos, yesterday’s space and a historical activity request. A missing measurement must not trigger irrelevant reconnect guidance.
- [x] Ask “ci sono dei PDF?” while Storage is pending or failed. A ready phone can still start a local file search. Avoid provider setup, including when no account exists.
- [x] Keep the same filters, file identities, marks, exclusions and counts after switching between Files and Overview. Replay the same transfer follow-up and total on both tabs.
- [x] Apply only replies compatible with their turn, session and dependencies. A poll from 500 to 501 free bytes must preserve a valid file response. A relevant manual edit, a different phone or cancellation must invalidate it.
- [x] Bound local context to the specified limits. Reopening historical results requires identity checks and grants no approval. Ensure no previous customer context is read.

## Verification

All seven desktop reproductions pass with the replay enabled by default. Targeted history, connection, disclosure and selection tests include cross-tab exclusions, stale answers, polling and current-versus-historical measurements.

## Blocked by

- [04 Accept a structured request from the current host](04-contract.md)
