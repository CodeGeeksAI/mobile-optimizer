# 20. Review activity for one phone

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 42](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can inspect and query the active phone's activity without seeing changes
made on another phone.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The current reader combines all phones. Isolation must hold before formatting
reports or generating assistant context.

## Acceptance criteria

- [ ] Add a device-scoped journal view to the engine and expose it in the CLI and
      desktop. Preserve deliberate existing all-device access where compatible. A
      filtered query must never return another phone's records.
- [ ] Show date, action, result, partial failures and recovery availability when known.
      Distinguish measured free-space change from selected bytes. Do not invent missing
      fields on old records.
- [ ] Support date ranges and use only the requested phone's results for assistant
      summaries. Do not display an undo or restore action unless supported and still
      available.
- [ ] Create interleaved records for two phones with the same friendly name. Check
      connected and disconnected queries, legacy entries and late responses after
      switching profiles.

## Blocked by

- [03 Switch and name isolated phone profiles](03-phone-profiles.md)
