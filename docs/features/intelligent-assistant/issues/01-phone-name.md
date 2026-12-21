# 01. Keep the active phone name consistent

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 1](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner who renames a phone sees that name everywhere the active device is
identified.

## Implementation recommendation

- **Model:** `gpt-6.2-sol`
- **Thinking:** `medium`

A focused presentation change with existing profile tests fits a smaller model.

## Acceptance criteria

- [ ] Rename a phone from the sidebar and verify Overview updates immediately. Keep the
      hardware model available as secondary information.
- [ ] Exercise a long name, narrow sidebar, both languages and both appearance settings.
      Avoid broken words, clipped status text or inaccessible edit controls.
- [ ] Reconnect and switch phones. Check that the alias follows the correct profile and
      history stays separate.
- [ ] Clear the alias and verify the fallback model. Nothing changes on Android.

## Blocked by

None (can start immediately).
