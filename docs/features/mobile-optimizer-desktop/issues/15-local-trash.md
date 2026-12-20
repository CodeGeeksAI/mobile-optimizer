# 15. Delete into verified local trash

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 25, 26](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can ask to delete screenshots, edit the proposed selection and send
approved files to recoverable local trash.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

The operation joins destructive changes, a second storage volume and a durable
recovery record. Every partial failure must preserve a valid copy.

## Acceptance criteria

- [ ] Implement selected-file trash in the plugin and expose it as the default Delete
      action in Files. Keep the existing grouped cleanup behavior explicit and separate.
- [ ] Show the editable exact selection, bytes, original phone and chosen local or
      external trash volume. Allow changing the trash location. Warn about unavailable
      storage and insufficient capacity.
- [ ] Require explicit media approval and confirmation. Store the recovery record with
      source identity and original location, verify each stored copy, then use the
      existing guarded removal path. Preserve recoverability even after interruption.
- [ ] On an unavailable or full volume, stop and retain unverified originals. Never
      switch volumes or fall back to permanent deletion. Journal completed and
      outstanding items separately.
- [ ] Start with 348 screenshots, exclude 10, add 3 after preview and confirm. Only the
      approved 338 unchanged files may leave the phone. Repeat with a replaced file and
      disconnected trash disk.

## Blocked by

- [06 Find files by origin, category, name and size](06-categories.md)
- [13 Move verified files and measure the result](13-verified-move.md)
