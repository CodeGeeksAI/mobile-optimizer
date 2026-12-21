# 07. Resolve ambiguous references before review

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 13, 14, 19, 34](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner resolves ambiguous instructions in place before any operation can use the
wrong files.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Selection provenance and review authority are safety-critical across both surfaces.

## Acceptance criteria

- [ ] For “prendimi i PDF” offer show, select or prepare a copy. Accept an equivalent
      typed clarification without repeating the question.
- [ ] If five files are visible and two different files marked, ask which set to use
      with counts. When the reference is unique open review directly. Never infer
      approval.
- [ ] Reproduce seven previously selected images, a fresh five-video view and “cancella
      questi”. No old image may reach review. A chat confirmation cannot start
      execution.
- [ ] When bounds conflict propose the corrected range and wait. If content recognition
      is unavailable offer an explicit alternative without applying it or dropping
      conditions.

## Blocked by

- [06 Replace searches and refine results safely](06-selection.md)
