# 11. Interpret an unfamiliar file description inside a transfer

**Status:** done

[Specification](../spec.md) · [User stories 1, 3, 4, 8, 9, 11](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Let the assistant help interpret an unusual description of the files to copy while the computer retains control of the operation.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Extending assisted filters to transfer requests requires an explicit boundary between remote interpretation and local planning.

## Acceptance criteria

- [x] Extend host candidate support to an unexecuted transfer goal. Validate the original verb and scope, and resolve the destination locally. Exercise the version 1 transfer example in the specification.
- [x] For desktop preserve the local verb, scope, customer context and destination. Build a minimal disclosure for just the unresolved filter description, applying the privacy contract and consent. Never forward a destination, personal name, path or inventory in this route.
- [x] Test a paraphrase requiring a scripted interpretation of file criteria. Verify a complete verified reply leads to the correct local draft and that a substituted operation, remote draft, injected destination or unexpected field is rejected at the boundary.
- [x] When the verb is ambiguous ask locally. If consent is denied, offline, or the provider cannot express a condition, keep known fields and offer editable filters. No broader selection, silent billing change or live operation.
- [x] Compare manual, host, offline and model-assisted results on the same files. No provider response or typed confirmation can start copy, move or deletion. Recheck destructive eligibility independently.

## Verification

Comparative tests of manual criteria, local and host proposals, and scripted remote filters verify identical files. Native and desktop tests reject remote drafts, bind returned filters to the original request and keep the editor usable after denial.

## Blocked by

- [08 Prepare a copy to a computer or network drive](08-destinations.md)
- [10 Validate meaning without reparsing the whole sentence](10-meaning.md)
