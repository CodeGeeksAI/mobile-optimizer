# 09. Show useful device details in Overview

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#device-details-storage-and-guided-archiving) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can expand the active phone details without reading the full Doctor report.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

The fields are already collected and need a small, well-defined extension to the report and UI.

## Acceptance criteria

- [ ] Expose manufacturer, API level, Android patch date and ADB version through the structured connection report while retaining its human-readable output.
- [ ] Keep the friendly name, model and current connection guidance visible. Put technical fields in an accessible disclosure with localized missing values.
- [ ] Check ready, unauthorized, missing tool, reconnect and a delayed response for another phone. Never reuse stale readings or add a full scan to the connection check.

## Blocked by

None. This ticket can start immediately.
