# 04. Accept a structured request from the current host

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 1, 3, 15](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Let a Codex or Claude Code user ask an unfamiliar file question and get the same verified result as desktop through a single host interpretation.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The same wire contract crosses Python, Rust, TypeScript and host instructions.

## Acceptance criteria

- [ ] Publish a versioned, closed candidate and outcome contract in the plugin. Specify permitted origins, field types, units, combinations, bounded sizes and typed reasons. Origin and permissions come from the trusted entry point.
- [ ] Deliver the first vertical case for a video ranking. Submit a host candidate with the original request, return measured results through the CLI and render those same results through the bridge. Preserve the old proposal invocation.
- [ ] Round-trip valid fixtures through the engine, native bridge and UI. Reject unsupported versions, unknown or duplicate keys, numeric coercion, extra operations, raw paths, executable text and approvals before state changes.
- [ ] Document how both hosts use the current model once. Regenerate Codex resources from their source. Verify no additional provider request is made by the engine, and report unobservable host usage as unavailable.

## Blocked by

- [01 Capture the reported failures as shared scenarios](01-replay.md)
