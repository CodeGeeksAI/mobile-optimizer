# 10. Choose a storage folder and ranking length

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#device-details-storage-and-guided-archiving) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can inspect a specific phone folder and choose how many large files to display.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `high`

The existing CLI already accepts these options. The main work is keeping saved reports and current UI scope consistent.

## Acceptance criteria

- [x] Expose an editable, validated shared folder and result count through the existing report controls. Preserve the full shared root and top 20 defaults.
- [x] Keep the actual scan root, time, coverage and result limit visible for live and saved reports. Distinguish device capacity, listed files and cached Android estimates.
- [x] Check custom and default queries against the CLI, including an invalid root, unreadable subtree, empty folder, a late result and an offline profile. Preserve unrelated file marks.

## Verification

- 14 Python tests selected by `-k test_storage` passed. The CLI retained
  the default and custom scopes, rejected invalid folders and limits, and
  preserved coverage and the original limit when reopening saved reports.
  Older reports use the recorded ranking title when available.
- Rust `storage_report_from_disk_fixture` passed against simulated ADB,
  including a custom folder with a zero limit and mismatched scopes.
- 41 Vitest checks passed across the Storage, cleanup and technical cleanup
  suites, including keyboard submission, offline profiles, a late refresh
  after disconnect and unchanged file marks.
- The integrated Chrome smoke check used mock IPC with `/sdcard/DCIM/`
  and a limit of 8 at 900 × 600 in both languages and both themes.
  No physical phone was used.

## Blocked by

None. This ticket can start immediately.
