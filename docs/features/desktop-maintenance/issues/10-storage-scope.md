# 10. Choose a storage folder and ranking length

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#device-details-storage-and-guided-archiving) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can inspect a specific phone folder and choose how many large files to display.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

The existing CLI already accepts these options. The main work is keeping saved reports and current UI scope consistent.

## Acceptance criteria

- [ ] Expose an editable, validated shared folder and result count through the existing report controls. Preserve the full shared root and top 20 defaults.
- [ ] Keep the actual scan root, time, coverage and result limit visible for live and saved reports. Distinguish device capacity, listed files and cached Android estimates.
- [ ] Check custom and default queries against the CLI, including an invalid root, unreadable subtree, empty folder, a late result and an offline profile. Preserve unrelated file marks.

## Blocked by

None. This ticket can start immediately.
