# Structured requests for Mobile Optimizer

**Status:** in-progress

The [baseline](baseline.md), [automated evaluation](evaluation.md) and
[live acceptance record](acceptance.md) distinguish implementation
coverage from the remaining [release checks](issues/16-acceptance.md).

## Problem Statement

In Codex or Claude Code a person can describe a goal in their own words.
In the desktop app the same request may stop at a generic hint, reach
the wrong tool or be rejected even when the model supplies the right filters.
“Copia le immagini di novembre 2026 sul PC” works in the reviewed checkout.
Moving “sul PC” to the front loses the request. A question about the size
of videos between two dates may return historical free space. A change of
operation can carry uncertain files from a copy into a move.

The [integration review](../intelligent-assistant/integration-review.md)
records the baseline, including seven UI reproductions. Preserve the
[intelligent assistant requirements](../intelligent-assistant/spec.md)
and [desktop workflows](../mobile-optimizer-desktop/spec.md). This change
replaces their interpretation and routing behavior where specified below.
It also addresses the review findings on selection and activity records.

## Solution

Let people speak freely within the phone management capabilities of the
installed plugin. The interpreter describes a goal in a small, versioned
format. The plugin decides what is supported, resolves local references,
measures results and prepares an editable view or review. Desktop and
command-line hosts use the same validation and planning rules.

- **Codex and Claude Code.** The current host can translate a novel request
  directly into a candidate. It need not find a matching built-in sentence
  or pay for a second model call. Keep the existing command workflows usable.
- **Desktop.** A verified local shortcut or complete local interpretation
  takes the fast path. For unresolved in-scope language, the configured
  assistant can supply a candidate within the disclosure and budget rules.
  No account is needed for local commands, manual controls or review.
- **Both.** A model can describe the desired outcome. Only the engine can
  bind that description to actual files, measurements, destinations or a
  plan. Only the established confirmation controls can authorize execution.

### What the owner sees

| Request or event | Expected result |
| --- | --- |
| “Copia le 5 immagini più grandi” | Show the five ranked images, check eligible items, set Copy and offer Choose folder. Show the measured count and size. |
| “Copia sul disco di rete gli ultimi due video registrati” | Rank by capture date from the camera, resolve the network destination locally and show the review when unambiguous. |
| “Mi porti sul computer le foto di novembre?” | If the action is unclear, offer Copy or Move. Ask for the year if unresolved. Keep the known filters through both answers. |
| “Mostrami i filmati che si mangiano più memoria” | Show videos ranked by size. Ask for a limit only if needed. Do not invent a top five or report overall free space. |
| “Quanto spazio occupano i video dal 2024-01-01 al 2024-01-02?” | Return a measured total over that inclusive interval. Keep the current view and marks. |
| “Quanto spazio libero avevo ieri?” | Use dated history for this phone. Explain when no such measurement exists. |
| “Ho bisogno di 20 GB senza toccare le foto” | Show measured options, overlaps and any shortfall. No silent relaxation, removal or claimed space from a copy. |
| “Mostrami gli screenshot e cancellali” | Present eligible files and the recoverable deletion review. A dedicated confirmation is still required. |
| New request fails after a successful search | Keep the prior list explicitly labelled as previous results. Show the new failure with a useful next action. |

## User Stories

1. As a plugin user, I can express a new goal in my host and use the same safe engine as desktop without invoking another model.
2. As an owner, I can word common requests naturally in Italian or English, with the destination or date before or after the subject.
3. As an owner, I can use routine commands offline and get help with novel wording from the connected assistant.
4. As an owner, I can answer one precise question or correct one field without retyping the rest of the goal.
5. As an owner, I can distinguish questions about current files, free capacity, saved measurements and recorded activity.
6. As an owner, I can move between tabs and continue a request using the latest valid results, manual marks and exclusions.
7. As an owner, I can tell which request produced a view, see progress, stop waiting and trust that older replies cannot replace my work.
8. As an owner, I can say “on my PC”, “to the network drive” or use a saved name without configuring special vocabulary in code.
9. As an owner, I can review the exact set for copy, move or deletion and keep uncertain matches out of automatic destructive selections.
10. As an owner, I can tell which bytes were copied, which originals remain and what is uncertain after an interruption.
11. As an owner, I can inspect the recipient, shared data, model, attempts, timing and usage, including a failed or discarded attempt.
12. As an owner, I can review, correct, disable or forget an explicitly taught phrase and reuse it with fresh results.
13. As an operator, I can reuse a deliberately saved professional shortcut without carrying personal context between customers.
14. As an owner, I can ask a multi-part phone question and see measured facts, estimates, unsupported parts and the next safe step.
15. As a maintainer, I can replay unseen wording, provider failures and multi-turn scenarios against the same expected outcomes in both interfaces.
16. As a release reviewer, I can distinguish automated evidence from a packaged app, real hosts, a real provider and physical device checks.

## Implementation Decisions

### A single turn and three trust boundaries

The shared engine owns the contract. Extend the existing proposal route and
capability catalog with a versioned candidate input and typed results. Keep
the previous CLI invocation working. A host can submit the original request
and candidate together. The original, local turn supplies evidence and
references. A model cannot replace it by echoing a different request.

1. **Candidate.** A local rule, a saved meaning, the current host or an
   authorized desktop provider proposes a goal. Treat all four as suggestions.
   The plugin advertises only the supported subset for the current channel.
2. **Validated interpretation.** The engine checks meaning, capabilities,
   session and applicable revisions. It binds references locally and returns
   a typed outcome. Only the engine can emit a trusted draft or a result.
3. **Plan and execution.** Existing read-only planning produces a review
   bound to the exact files and target. Execution remains a separate command
   gated by a new explicit approval. A candidate is never an execution input.

For example, the CLI host can express the intended meaning of “Copia sul
disco di rete gli ultimi due video registrati” in this form.

```json
{
  "version": 1,
  "kind": "request",
  "action": "prepare",
  "operation": "copy",
  "scope": "library",
  "criteria": {
    "category": "video",
    "source": "camera",
    "date_basis": "capture",
    "latest": 2
  },
  "destination": { "kind": "network" }
}
```

This is a candidate for local validation. The narrower desktop provider
contract can describe just the unresolved file criteria for the same turn.

```json
{
  "version": 1,
  "kind": "criteria",
  "criteria": {
    "category": "video",
    "source": "camera",
    "date_basis": "capture",
    "latest": 2
  }
}
```

The local envelope retains the operation, scope and destination. This
extends the existing filter-only provider path to the *filter portion* of
a draft. Keep the Rust and UI prohibition on remotely supplied transfer
drafts. If a verb cannot be established locally, offer safe action choices
instead of assuming copy, move or deletion. If an unresolved reference or
qualifier cannot safely be disclosed, keep it local and ask about it.

### Contract rules

| Field or outcome | Required behavior |
| --- | --- |
| Version and kind | Version 1 uses closed variants. Document required and optional fields, types, units, bounds and permitted combinations per variant. Reject unknown versions, extra or duplicate keys and invalid values before use. |
| Action | Use installed capabilities for browsing, selection, refinement, totals, history, diagnostics and draft preparation. Restrict each origin to its allowed subset. No arbitrary tools, code, UI, approval, paths, plan identifiers or executable arguments. |
| Scope | Distinguish the library, a reranked query, frozen results and current marks. References and their revisions come from local state. A new search cannot implicitly inherit an old scope. |
| Criteria | Preserve source, media class, final extensions, names, number, units, comparison boundaries, dates and date basis, ordering, negations and exclusions. Keep private literals local. No invented defaults for missing consequential fields. |
| Destination | An optional kind or local reference. Only explicit registrations and verified folders resolve to a target. A name from the model cannot bind a path. |
| Clarification | The candidate may report missing fields. The engine verifies the need, retains validated slots and supplies localized choices. No model-authored controls. |
| Outcome | Distinguish ready, missing information, conflicting sets, unresolved language, unsupported capability, unrelated topic, disclosure required, unavailable device, obsolete turn, cancelled, provider failure and budget limit. Map these to existing statuses plus typed reasons where possible. |
| Evidence | Local results carry count, bytes, measured time, coverage, exclusions and uncertainty as applicable. Distinguish known zero, partial and unknown. Report source and freshness for estimates or history. |

Check explicit constraints individually against the original request and
trusted context. Accept an equivalent representation even if the old parser
cannot reconstruct the entire sentence. A schema-valid response with a lost
negation, year, scope, unit or action is unsafe. Reject the conflicting part,
retain verified fields and ask about what remains. A novel interpretation
that cannot be independently checked needs an explicit meaning choice before
it changes the view. A choice of meaning never confirms an operation.

### Routing and context

- Classify each turn once in the plugin. Distinguish a missing value from
  a wording gap. Ask for a missing year directly. Try the permitted model
  for an unfamiliar paraphrase with enough information. A generic local
  clarification must not suppress the latter. An empty measured result is
  final for its coverage. Unrelated requests get a brief phone-only redirect.
- Use the existing exact, explicit phrase catalog and composable linguistic
  rules for the local path. Parse meaningful slots independently of order.
  Keep installed capabilities, learned interpretations and configured
  destinations separate. A single word such as “spazio” or an ISO date
  cannot establish historical intent.
- Track the turn, phone, customer session and relevant view dependencies
  locally. File searches depend on the appropriate inventory and filters.
  Follow-ups also depend on referenced marks, exclusions or frozen sets.
  Capacity answers depend on the measurement. Transfer review additionally
  depends on the selected file versions, operation and destination identity.
  A free-space poll must not invalidate an independent file search.
- Keep the original bounds of 20 local view snapshots per conversation, six relevant
  exchanges and three relevant view summaries within 2,000 context tokens.
  A follow-up uses current state before older conversation. Do not send
  transcripts or raw inventories. Invalidate pending questions on a topic
  switch, incompatible edit, cancellation, phone change or customer handover.
- On a fresh successful search replace the prior results, marks and response
  together with Undo. A total preserves the view. Rerank “solo WhatsApp”
  over the library and intersect “fra questi” with the frozen identities.
  Ask before replacing an active plan. Never restore approval through Undo.
  Show immediate progress and Stop. Keep controls in the app language,
  answers and recovery in the question language with a shared fallback.

### Privacy, failure and authority

- Follow the [existing privacy rules](../intelligent-assistant/spec.md#local-memory-and-privacy).
  Keep remote input minimal. For the new transfer-filter route remove paths,
  names, device identifiers, target and execution details locally. If a safe
  request cannot be formed, ask locally. Honor disclosure review and refusal.
  Treat metadata and provider text as data. No implicit provider or billing change.
- Use schema-constrained output where supported per model and billing route.
  Test ChatGPT plan, Codex API and Claude API separately. Retain strict local
  decoding on every route. No unvalidated prose fallback. Handle unavailable
  models, refusal, truncation, malformed replies, timeout, quota and disconnect
  individually. Preserve local work and offer an applicable recovery.
- Keep the default per-request limits of 10,000 model tokens, three calls
  including at most one correction, ten local consultations and 60 seconds
  of cumulative provider wait. Require explicit continuation at a limit.
  Account for dispatched attempts even if a reply is discarded. Distinguish
  unknown usage, estimated usage and actual zero. Show details on demand.
  Host usage outside engine visibility stays unavailable.
- When marks differ from results, request the intended set by count unless
  explicitly named. Recheck automatically marked items when the operation
  changes. Keep ambiguous items separate for move or deletion. Default to
  [recoverable deletion](../../adr/0005-recover-deleted-files-locally.md).
  Revalidate the mount, capacity, phone and file versions before acting.
  Preserve separate approvals and stop dependent work after a failure.
- Persist verified copies and uncertain removal outcomes before a pause can
  hide them. Reconcile resumed work without double counting. Activity must
  agree with the transfer, trash and recovery records.
- Teach only after an explicit review of meaning. Recompute results on reuse.
  Keep personal shortcuts per phone, temporary conversations ephemeral and
  professional shortcuts separately curated. End-session cleanup must work
  even after interruption and within the same running desktop process.

## Testing Decisions

Use shared synthetic phones, scripted providers, local destinations and the
existing CLI, Rust bridge and React test surfaces. Use the same expected
identities, measurements and effects for manual controls, a host candidate,
desktop local interpretation and a simulated provider where applicable.

- Retain the [existing regression inventory](../intelligent-assistant/regression.md)
  of at least 200 distinct scenarios. Reuse all 24 review phrases and seven
  UI reproductions. Specify expected outcomes independently of today's parser.
  Add unseen IT/EN paraphrases with frozen expected results before tuning.
  Keep alternate phrasings separate from the distinct scenario count.
- Check candidate acceptance and rejection, applied filters, ordered IDs,
  selection provenance, displayed counts, coverage, pending questions,
  target identity, provider traffic, token receipts, approvals and journal.
  Include both a correct candidate for “Show me the top 5 videos by size”
  and a plausible reply that drops a constraint.
- Require all mandatory examples and safety cases to pass. Report separate
  success, correct clarification, unsupported, wrong-result and unnecessary
  provider-call counts by route and language. Compare to the same baseline.
  No silent condition loss, cross-customer data, unapproved writes or model
  traffic on the agreed offline path. Report clicks and time to first feedback.
- Recheck a packaged macOS build against matching plugin and host versions,
  two authorized Android customers in one process, mounted NAS and approved
  disposable files. Include authorized live provider checks by billing route.
  Report blocked or untested cases separately from passing evidence.

## Out of Scope

- General chat, analysis of personal media contents, automatic execution,
  model training and remote storage of the personal phrase catalog.
- New payment methods, silent cloud fallback, direct NAS authentication,
  automatic mounting or new operating systems.
- Replacing the transfer engine or weakening existing confirmations.

## Further Notes

Follow [local operations](../../adr/0003-keep-desktop-operations-local.md),
[shared engine delivery](../../adr/0004-share-the-engine-with-the-desktop-app.md)
and the [glossary](../../../GLOSSARY.md). Implement each capability in the
plugin first, then expose and test it through desktop in the same change.
Maintain the [host guide](../../../plugins/mobile-optimizer/skills/mobile-optimizer/SKILL.md)
and regenerate derived resources when required. Include automated checks
with each ticket. The final regression ticket integrates those checks.

### Implementation tickets

Follow direct blockers in the last section of each ticket. Recommendations
refer to the coding agent, independent of the runtime provider.

| Ticket | Blocked by | Recommended model | Thinking |
| --- | --- | --- | --- |
| [01 Capture the reported failures as shared scenarios](issues/01-replay.md) | None | `gpt-6.3-astra` | `high` |
| [02 Recheck the file set for each operation](issues/02-selection.md) | 01 | `gpt-6.3-astra` | `xhigh` |
| [03 Show verified progress and uncertain removals in Activity](issues/03-activity.md) | 01 | `gpt-6.3-astra` | `xhigh` |
| [04 Accept a structured request from the current host](issues/04-contract.md) | 01 | `gpt-6.3-astra` | `xhigh` |
| [05 Route one turn consistently across tabs and history](issues/05-context.md) | 04 | `gpt-6.3-astra` | `xhigh` |
| [06 Compose common requests offline in either word order](issues/06-language.md) | 04 | `gpt-6.3-astra` | `high` |
| [07 Keep the understood parts of an incomplete request](issues/07-clarify.md) | 05, 06 | `gpt-6.3-astra` | `high` |
| [08 Prepare a copy to a computer or network drive](issues/08-destinations.md) | 02, 07 | `gpt-6.3-astra` | `xhigh` |
| [09 Request structured filters with consent and accurate receipts](issues/09-provider.md) | 05 | `gpt-6.3-astra` | `xhigh` |
| [10 Validate meaning without reparsing the whole sentence](issues/10-meaning.md) | 07, 09 | `gpt-6.3-astra` | `xhigh` |
| [11 Interpret an unfamiliar file description inside a transfer](issues/11-assisted-copy.md) | 08, 10 | `gpt-6.3-astra` | `xhigh` |
| [12 Answer complex phone goals from measured evidence](issues/12-evidence.md) | 10 | `gpt-6.3-astra` | `xhigh` |
| [13 Teach and reuse a meaning without carrying customer data](issues/13-shortcuts.md) | 11 | `gpt-6.3-astra` | `xhigh` |
| [14 Keep the answer, filters and files in sync](issues/14-workspace.md) | 02, 10 | `gpt-6.3-astra` | `high` |
| [15 Measure interpretation and actual effects across both surfaces](issues/15-evaluation.md) | 03, 12, 13, 14 | `gpt-6.3-astra` | `high` |
| [16 Verify the packaged app and real command-line hosts](issues/16-acceptance.md) | 15 | `gpt-6.3-astra` | `high` |
