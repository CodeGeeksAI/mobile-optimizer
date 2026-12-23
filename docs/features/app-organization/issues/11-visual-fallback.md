# 11. Inspect an authorized launcher image

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#launcher-support) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 4, 19

## What to build

Offer temporary local visual analysis when structured layout reading leaves gaps.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

A screen can reveal unrelated private data while a visual match can still be ambiguous.

## Acceptance criteria

- [ ] Explain the missing evidence and request capture of the selected view only. Refuse capture if the target or exclusion of unrelated windows cannot be established. Declining preserves manual guidance.
- [ ] Process the capture locally. Require a separate image preview and disclosure decision for any optional remote analysis. Consent to names or capture alone never permits a remote image.
- [ ] Discard images and raw interface data on success, cancellation and failure. Verify absence from history, logs, recovery data and provider requests without consent.
- [ ] Use invented screens to test an overlay, a notification, two similar icons and cancellation. An uncertain visual match cannot authorize movement or prove restoration.

## Blocked by

- [10 Read the arrangement and guide manual changes](10-layout-guidance.md)
