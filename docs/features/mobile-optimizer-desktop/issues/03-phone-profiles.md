# 03. Switch and name isolated phone profiles

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 6](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner can give phones familiar names, choose one of several and work without
carrying another phone's state across.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Device identity must survive duplicate names, reconnections and out-of-order results
across two interfaces.

## Acceptance criteria

- [ ] Expose attached identities and explicit device targeting through the engine.
      Support an automatic single-phone choice and an explicit choice when several
      devices or emulators are present.
- [ ] Keep editable names and last contact on the computer. Treat names as labels even
      when two phones have the same name.
- [ ] Scope each request and response to its originating profile. A switch clears the
      visible device data, pending actions and approvals from the previous profile.
- [ ] Use two simulated phones with the same display name. Return a late result for the
      first after switching and verify that the second phone's Overview stays correct.

## Blocked by

- [01 Open the desktop app and check the phone](01-phone-overview.md)
