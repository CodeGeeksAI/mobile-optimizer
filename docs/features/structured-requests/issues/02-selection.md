# 02. Recheck the file set for each operation

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 6, 9](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Make a command, follow-up and manual operation change review the same eligible files.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Eligibility can change between a harmless copy and removal of an original.

## Acceptance criteria

- [ ] With two results and three different marks, both “copia sul PC” and “copia questi sul PC” offer the two counts. Honor an explicit answer about which set to use. Check different identities even if counts are equal.
- [ ] Track individual manual marks, automatic marks and manual exclusions. Compare direct move or delete to “Copia le 2 immagini più grandi” followed by “spostale”, “eliminali” or the corresponding button.
- [ ] Keep the uncertain image out of automatic destructive candidates. Allow explicit review of uncertain items under the existing safeguards. Recompute counts and bytes.
- [ ] Invalidate review on operation, identity, file version, phone, destination or relevant selection changes. Undo, a chat confirmation and reopening a view grant no approval. Verify no file operation is run before the dedicated confirmation.

## Blocked by

- [01 Capture the reported failures as shared scenarios](01-replay.md)
