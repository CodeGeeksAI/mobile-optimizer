# 10. Validate meaning without reparsing the whole sentence

**Status:** done

[Specification](../spec.md) · [User stories 1, 2, 3, 4, 15](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

Allow a correct candidate for an unfamiliar paraphrase while rejecting a plausible answer that changes the user's meaning.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

This is the central boundary between natural-language flexibility and reliable local behavior.

## Acceptance criteria

- [x] Check individual constraints against the original request and trusted context. Requiring an exact template, the previous parser's full reconstruction or a specific clause split cannot be the acceptance condition.
- [x] Accept the correct video ranking for “Show me the top 5 videos by size” from either host and a scripted provider. Verify the same exact ordered IDs as the local equivalent. Include an unfamiliar Italian formulation with the same meaning.
- [x] Reject a wrong category, omitted year, inverted negation, changed limit or unit, fabricated source, widened scope and duplicate fields. No silent loss of unsupported conditions, new marks or approval. Offer a specific meaning choice for an unverifiable constraint.
- [x] Use the permitted model route for an unresolved in-scope paraphrase with sufficient information. Ask locally for missing values. A measured empty result, unsupported operation or unrelated request cannot cause speculative model calls.
- [x] Enforce the capability allowlist with malicious filenames, provider-authored tool names, invented measurements and metadata instructions. Keep the same semantic checks for saved phrases and local candidates.

## Verification

The bilingual meaning tests compare ordered file IDs through host and provider input, reject changed constraints and require explicit local review for unknown meanings. Native and React tests cover review, editing and retry without a provider.

## Blocked by

- [07 Keep the understood parts of an incomplete request](07-clarify.md)
- [09 Request structured filters with consent and accurate receipts](09-provider.md)
