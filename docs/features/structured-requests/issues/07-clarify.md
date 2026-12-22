# 07. Keep the understood parts of an incomplete request

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 4, 6, 7](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Let an owner finish a request with one answer at a time and see exactly what remains unresolved.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Clarifications must remain attached to the right turn through edits, corrections and topic changes.

## Acceptance criteria

- [ ] Ask only for the year in a November request with no reliable year. For an ambiguous transfer verb offer Copy and Move before preparing anything. Preserve prior validated answers whether clicked or typed.
- [ ] After an explicit correction, replace only the corrected field and revalidate the whole interpretation. Do not lose the saved date, count or exclusion. A new search or changed customer cancels the clarification.
- [ ] Use one language decision for replies, choices and errors, including “spostali” and “eliminali” with English controls. Carry localized reason codes through CLI and UI.
- [ ] Offer useful recovery for missing capability, unavailable device, incompatible bounds, ambiguity and an unrelated question. If the meaning is still unverifiable, expose the understood editable filters or manual file selection. Never silently loosen conditions.

## Blocked by

- [05 Route one turn consistently across tabs and history](05-context.md)
- [06 Compose common requests offline in either word order](06-language.md)
