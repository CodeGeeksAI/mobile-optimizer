# 25. Turn requests into reversible UI edits

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 35, 36, 37, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can type a goal, see the application navigate and update filters or
selection, then refine those results with the mouse or another sentence.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

This boundary translates untrusted proposals into application state while protecting
the owner's intent across asynchronous responses.

## Acceptance criteria

- [ ] Use one state for typed requests and direct controls. Show editable criteria and
      the originating request. Distinguish show, select, explain, narrow and undo. Leave
      the owner free to stop without an operation.
- [ ] Permit only validated structured changes. Evaluate literal filename checks locally
      when possible. Keep private content local by default. Never grant command,
      confirmation or deletion authority to a model response.
- [ ] From Overview ask for summer 2024 photos, deselect one and exclude July. Verify
      the exclusion survives and undo restores the prior selection. Test WhatsApp
      browsing and exact versus partial filename matching in both languages.
- [ ] Keep the last valid view on malformed output or an ambiguous request. Clarify
      unsupported content recognition rather than matching filenames. Require separate
      consent before sharing personal media with any external service.
- [ ] Use scripted proposals and delayed responses. Simulate a change of active phone
      before a reply and verify it cannot replace the new view or leak the previous
      selection.

## Blocked by

- [07 Search by meaningful dates](07-dates.md)
- [08 Mark files without starting an operation](08-selection.md)
- [22 Ask Codex about measured storage](22-codex.md)
