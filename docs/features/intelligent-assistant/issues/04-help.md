# 04. Offer only available phone actions

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 2, 3, 40](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner asks what the assistant can do and sees relevant, working controls for this
phone.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The initial capability descriptions must serve both local help and later validation.

## Acceptance criteria

- [ ] Expose the installed and currently usable phone capabilities with supported
      inputs, outputs, permissions, side effects and available presentations.
      Demonstrate a working help action for browsing files.
- [ ] Explain missing prerequisites and disconnected or unsupported tools. Never
      advertise an unavailable diagnostic as a measured result.
- [ ] Answer only phone management questions. Redirect an unrelated prompt briefly
      without invoking a general chat or changing state.
- [ ] Test Italian questions on English UI and the reverse. Keep permanent controls in
      the configured language and assistant messages in the question language.

## Blocked by

None (can start immediately).
