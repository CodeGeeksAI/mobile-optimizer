# 08. Prepare a copy to a computer or network drive

**Status:** done

[Specification](../spec.md) · [User stories 2, 8, 9, 13](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Turn a complete local transfer request into an editable, verified review with the fewest necessary decisions.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Matching a destination label to the correct mounted volume must withstand substitution and disconnection.

## Acceptance criteria

- [x] Resolve a generic destination kind or an explicitly configured alias locally. Test one matching registration, two of the same kind, duplicate names, no registration, a renamed target and a disconnected or substituted volume.
- [x] With no path, “Copia le 5 immagini più grandi” opens Copy with matching files checked and a folder choice. With no unique destination keep the files and operation while the owner chooses or reconnects.
- [x] Prepare “copia gli ultimi 2 video registrati sulla NAS” and a network-drive paraphrase on changing fixture names. Check capture order, file identities and the intended folder. Never silently substitute the last used folder.
- [x] Before review and execution check phone, mount identity, access, capacity, collisions and exact file versions. Do not create customer folders before approval.
- [x] With one registered target, complete coverage and no conflict, the agreed professional move takes one confirmation after submission and zero model calls. Verify each copied file before removing its original.

## Verification

Named-destination tests cover type, ambiguity, changed registration, collision, mount and device checks. Python, native transfer and desktop tests verify the review and checked removal. See ticket 16 for the separate real-device run.

## Blocked by

- [02 Recheck the file set for each operation](02-selection.md)
- [07 Keep the understood parts of an incomplete request](07-clarify.md)
