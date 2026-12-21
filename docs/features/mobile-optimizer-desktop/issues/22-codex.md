# 22. Ask Codex about measured storage

**Status:** done

[Specification](../spec.md) · [User stories 31, 32, 40, 41](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can connect Codex and explicitly ask it to explain the current storage
report in their language.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

A provider boundary combines authentication, privacy and billing with a read-only
product experience.

## Acceptance criteria

- [x] Introduce the first provider through a shared request and result contract. Start
      the official Codex authorization flow from one action and handle missing
      prerequisites, refusal, cancellation and reconnection.
- [x] Prefer supported ChatGPT plan access for eligible users. Offer an explicit
      personal API-key option. Show billing mode before the first request. Never import
      client secrets, log credentials or switch automatically to paid use.
- [x] Only a deliberate request sends the question and relevant aggregates. Keep device
      identifiers, paths, inventories and media local. Isolate the assistant from direct
      command execution and file changes.
- [x] Show the explanation against the current report. On quota, authorization or
      connectivity failure, retain the report and local controls. Connecting or scanning
      alone triggers no inference.
- [x] Use a simulated provider to inspect the outgoing request and test denied login,
      rate limits and malicious output. Verify the supported real sign-in path
      separately before release.

## Blocked by

- [04 Inspect storage from Overview](04-storage.md)

## Release verification

Provider responses were simulated. Live account authorization and billing
are tracked separately under [release acceptance](31-release-acceptance.md).
