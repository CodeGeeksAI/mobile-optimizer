# 23. Ask Claude through a supported connection

**Status:** done

[Specification](../spec.md) · [User stories 31, 32, 41](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can choose Claude and receive the same grounded storage explanation
without losing local state.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The second integration needs to respect the boundary between the official client and
third-party authentication.

## Acceptance criteria

- [x] Use the shared provider contract and one guided entry point. Distinguish the
      unmodified official Claude Code client's supported sign-in from embedded Claude
      access. Do not copy subscription tokens or promise plan eligibility from a local
      installation.
- [x] Offer an explicitly configured personal API key through a supported integration.
      Label the active billing method and explain unsupported configurations without
      forcing a different provider or charge.
- [x] Reproduce the same minimal request, language, read-only behavior and failure
      handling as Codex. Provider changes must not expose the other provider's
      conversation or credentials.
- [x] Exercise success, declined authorization, absent credentials and quota exhaustion
      with simulated responses. Verify the actual supported route separately with an
      authorized account before release.

## Blocked by

- [22 Ask Codex about measured storage](22-codex.md)

## Release verification

Provider responses were simulated. Live account authorization and billing
are tracked separately under [release acceptance](31-release-acceptance.md).
