# 02. Recheck the file set for each operation

**Status:** done

[Specification](../spec.md) · [User stories 6, 9](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Make a command, follow-up and manual operation change review the same eligible files.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Eligibility can change between a harmless copy and removal of an original.

## Acceptance criteria

- [x] With two results and three different marks, both “copia sul PC” and “copia questi sul PC” offer the two counts. Honor an explicit answer about which set to use. Check different identities even if counts are equal.
- [x] Track individual manual marks, automatic marks and manual exclusions. Compare direct move or delete to “Copia le 2 immagini più grandi” followed by “spostale”, “eliminali” or the corresponding button.
- [x] Keep the uncertain image out of automatic destructive candidates. Allow explicit review of uncertain items under the existing safeguards. Recompute counts and bytes.
- [x] Invalidate review on operation, identity, file version, phone, destination or relevant selection changes. Undo, a chat confirmation and reopening a view grant no approval. Verify no file operation is run before the dedicated confirmation.

## Verification

Plugin selection, deletion, combined and transfer checks cover automatic and manual marks, conflicting sets and changed file versions. React tests exercise both direct controls and follow-ups. The restore setup now explicitly marks the uncertain synthetic PNG.

## Blocked by

- [01 Capture the reported failures as shared scenarios](01-replay.md)
