# 04. Accept a structured request from the current host

**Status:** done

[Specification](../spec.md) · [User stories 1, 3, 15](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Let a Codex or Claude Code user ask an unfamiliar file question and get the same verified result as desktop through a single host interpretation.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The same wire contract crosses Python, Rust, TypeScript and host instructions.

## Acceptance criteria

- [x] Publish a versioned, closed candidate and outcome contract in the plugin. Specify permitted origins, field types, units, combinations, bounded sizes and typed reasons. Origin and permissions come from the trusted entry point.
- [x] Deliver the first vertical case for a video ranking. Submit a host candidate with the original request, return measured results through the CLI and render those same results through the bridge. Preserve the old proposal invocation.
- [x] Round-trip valid fixtures through the engine, native bridge and UI. Reject unsupported versions, unknown or duplicate keys, numeric coercion, extra operations, raw paths, executable text and approvals before state changes.
- [x] Document how both hosts use the current model once. Regenerate Codex resources from their source. Verify no additional provider request is made by the engine, and report unobservable host usage as unavailable.

## Verification

The host guide includes a versioned example. Tests compare ordered IDs and bytes through Python and Rust against a shared phone fixture. Native checks exercise largest videos and recent photos, extra fields, duplicate keys and a mismatched phone. The React test injects a host candidate and verifies the displayed ranking. Live host checks are tracked separately in ticket 16.

## Blocked by

- [01 Capture the reported failures as shared scenarios](01-replay.md)
