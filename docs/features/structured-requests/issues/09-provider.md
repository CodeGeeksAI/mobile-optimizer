# 09. Request structured filters with consent and accurate receipts

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 3, 7, 11](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Let a desktop user submit an unfamiliar search and understand what was shared and paid for even if the answer fails.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The provider route must preserve privacy, entitlement, dispatch accounting and cancellation independently.

## Acceptance criteria

- [ ] Exercise ChatGPT plan, Codex API and Claude API as separate adapters using scripted streams. Negotiate supported schema output per route and model. Require closed local decoding even when native schema enforcement is unavailable.
- [ ] Share only the permitted minimal question or masked fields. Exercise disclosure preview, exact recipient and payload, denial, changed disclosure and blocked identifiers. Preserve local search and manual controls after denial.
- [ ] Separate malformed or truncated replies, rejection, disconnect, unavailable model, network timeout, rate limit and cancellation. Do not silently retry on another billing method, model or provider.
- [ ] Record each dispatched attempt against its original turn, separately from applying its response. Retry the same text after success, then reject it. A prior receipt must not appear as the new attempt. Preserve known consumption for discarded replies, mark unavailable values and distinguish local zero.
- [ ] Test the default 10,000-token, three-call, one-correction, ten-consultation and 60-second cumulative provider limits. Keep estimates separate from charges. Require explicit continuation, recheck state and never reset a budget on an automatic retry.

## Blocked by

- [05 Route one turn consistently across tabs and history](05-context.md)
