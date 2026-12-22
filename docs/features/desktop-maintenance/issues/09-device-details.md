# 09. Show useful device details in Overview

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#device-details-storage-and-guided-archiving) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can expand the active phone details without reading the full Doctor report.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

The fields are already collected and need a small, well-defined extension to the report and UI.

## Acceptance criteria

- [x] Expose manufacturer, API level, Android patch date and ADB version through the structured connection report while retaining its human-readable output.
- [x] Keep the friendly name, model and current connection guidance visible. Put technical fields in an accessible disclosure with localized missing values.
- [x] Check ready, unauthorized, missing tool, reconnect and a delayed response for another phone. Never reuse stale readings or add a full scan to the connection check.

## Verification

- The three `test_doctor.py` tests and the Rust `actual_plugin_through_native_bridge`
  test passed with simulated ADB. Doctor reuses its existing property and
  version reads.
- All 11 tests in `overview.test.tsx` passed, including unavailable fields,
  reconnect with a changed patch date and a delayed reply for another phone.
- Headless Chrome with a simulated bridge passed at 900 × 600 in English and
  Italian with both themes. Tab showed focus, Enter opened the details and
  Space closed them. A long manufacturer name wrapped without horizontal
  overflow. No physical phone was used.

## Blocked by

None. This ticket can start immediately.
