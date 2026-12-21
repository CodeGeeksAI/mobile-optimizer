# 29. Install a self-contained macOS build

**Status:** in-progress

[Specification](../spec.md) · [User stories 1](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can install a signed macOS application and open the connection guide
without installing Python or starting a terminal.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Packaging the existing engine must preserve identity, permissions and resource
discovery outside the developer environment.

## Acceptance criteria

- [x] Build a self-contained macOS package with its tested Python engine, runtime and
      rules. Locate resources from a normal application launch, including paths with
      spaces. Keep desktop dependencies out of the standalone plugin.
- [x] Deliver the guided ADB prerequisite path, with consent if installation is needed.
      Verify redistribution rights before bundling any third-party tool. Do not require
      the owner's development environment.
- [x] Prepare signing and notarization for direct distribution with protected
      credentials. Distinguish a development build from a verified distributable. Never
      publish an unsigned candidate as a signed release.
- [ ] Smoke-test on a clean Mac without developer Python, from outside the checkout,
      with ADB absent and present. Record the architectures exercised and confirm the
      standalone plugin still runs independently.

## Blocked by

- [02 Guide first connection without a terminal](02-guided-setup.md)

## Verification

The arm64 development app ran outside the checkout in a path containing
spaces, with a bundled runtime, no Python on PATH and isolated settings.
A missing ADB produced the consent preview. The relocated window reached
a simulated unauthorized phone. The standalone plugin also ran independently.
See the [build guide](../../../../desktop/DEVELOPMENT.md) for reproduction.

A clean Mac installation and Developer ID distribution are unverified.
Keep release acceptance open until those checks have real evidence.
