# 16. Confirm permanent deletion explicitly

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 30](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can deliberately choose permanent deletion for a reviewed set without a
recoverable trash copy.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The irreversible path must resist stale approval, mode changes, broadening and
accidental fallback.

## Acceptance criteria

- [ ] Make permanent deletion an explicit alternative to local trash. Show the original
      phone, files, count, size and irreversibility before a dedicated confirmation.
- [ ] A typed request, a saved preference or an unavailable trash disk can never grant
      approval. Changing the mode, device or selection invalidates the plan.
- [ ] Require the engine's explicit media authorization, confirmation and guarded
      removal. Reject unsafe paths, skip changed or uncertain items, and distinguish
      refused removals from successes.
- [ ] Test cancellation, missing confirmation, wrong device, path substitution, manual
      exclusions and new arrivals. Confirm actual removals in the journal and never
      offer recovery for permanently deleted files.

## Blocked by

- [15 Delete into verified local trash](15-local-trash.md)
