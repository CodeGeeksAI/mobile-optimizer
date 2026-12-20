# 01. Open the desktop app and check the phone

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 2, 4, 5, 45](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

An owner opens a Mac window and sees whether a single connected Android phone is
ready, with its identity, battery and storage.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The first desktop interaction crosses the native process boundary and defines how
later views distinguish a usable report from a successful process exit.

## Acceptance criteria

- [ ] Expose readiness and recoverable errors from the plugin in machine-readable form
      without breaking existing report consumers. Preserve English source commands and
      both host workflows.
- [ ] Run the same read-only connection check through a Tauri 2 window, React and
      TypeScript controls, and a narrow Rust bridge to Python. Leave the standalone
      runtime independent of desktop dependencies.
- [ ] Follow mock D for Overview, Storage and Files navigation. Show model, Android
      version, battery, free and total storage only for a ready phone. Clear stale
      values on disconnect.
- [ ] Detect an already attached phone and a later attachment automatically. Show “not
      ready” for an unauthorized report even if the command exits successfully.
- [ ] In the simulated CLI and desktop, exercise no device, late attach, ready and
      unplug. Check system language, English and Italian overrides, light and dark
      appearance, keyboard focus and zero AI calls.

## Blocked by

None (can start immediately).
