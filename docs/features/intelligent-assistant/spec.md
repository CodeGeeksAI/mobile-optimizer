# Intelligent Assistant for Mobile Optimizer

**Status:** ready-for-agent

## Problem Statement

An owner asks for five recent photos and then asks “ci sono dei pdf?”.
The app can leave the photos on screen with generic advice. An earlier
selection can also outlive a new search. Someone who then asks to move
“these” may see a review for different files. A shop operator asking
“spostami tutte le foto sulla nas” expects a short, predictable route to
the correct archive even without a model connection.

## Solution

Use one goal field across the app. Show progress immediately. Give a
measured answer, open matching results or ask the smallest question needed
to continue. Interpret common requests locally and reserve a connected
assistant for requests that need it. Let people teach the app familiar
phrases. Keep every search, calculation and file operation under the same
local controls used by the plugin. With a ready phone, one configured NAS,
complete coverage and no conflicts, the operator can review and start a
move with one click after submitting the request, using zero provider tokens.

## User Stories

1. As an owner, I want my chosen phone name in Overview and the sidebar, so I can check the active phone before acting.
2. As an owner, I want phone-specific help based on available tools, so I know which tasks I can perform now.
3. As an Italian speaker using English controls, I want replies in Italian, so I can understand errors and choices.
4. As an owner, I want immediate progress and a stop control, so I can tell whether a long request is working.
5. As an owner, I want to compose another request while waiting, so a delayed answer cannot overwrite newer work.
6. As an owner, I want “ci sono dei pdf?” to show a count, bytes and a list, so I can browse without selecting anything.
7. As an owner, I want to search for any file extension and combine it with filters, so I can find uncommon formats.
8. As an owner, I want to distinguish photos, images, camera shots, chat media and screenshots, so my archive contains what I expect.
9. As an owner, I want everyday variations of the same request to work offline, so I can use my own words without spending tokens.
10. As an owner, I want numeric questions answered from the relevant results without losing my view, so I can compare options.
11. As an owner, I want empty results, inaccessible folders and failed scans distinguished, so I understand what was checked.
12. As an owner, I want alternatives with measured counts, so I can relax a filter myself.
13. As an owner, I want the app to ask about ambiguous verbs, so “prendimi i PDF” cannot silently become a transfer.
14. As an owner, I want unsupported or contradictory conditions explained, so I can correct my question without losing work.
15. As an owner, I want a new search to replace stale selections with Undo, so hidden files cannot become accidental targets.
16. As an owner, I want follow-ups to preserve my manual edits, so a file I excluded stays excluded.
17. As an owner, I want to filter within a prior result set or rerank across the library, so I control the scope.
18. As an owner, I want to revisit earlier results by asking, so I can compare searches without reconstructing filters.
19. As an owner, I want a clear choice between visible and selected files, so “spostali” targets the intended set.
20. As an owner, I want a compact conversation with optional history, so my files remain the focus.
21. As an owner, I want temporary conversations and control over saved preferences, so I decide what my computer retains.
22. As an owner, I want to reuse a verified interpretation locally, so repeating a familiar phrase costs no model tokens.
23. As an owner, I want to inspect and forget learned phrases, so a mistaken interpretation is easy to correct.
24. As an owner, I want personal details kept local and any required sharing shown first, so I can decide what leaves my computer.
25. As an owner, I want my phone data treated as data only, so a filename or message cannot authorize an action.
26. As an owner, I want the app to reject a plausible but wrong model proposal, so a video request never silently selects photos.
27. As an owner, I want a local fallback and relevant recovery options, so provider or network failures do not block browsing.
28. As an owner, I want cost and usage details on demand, so I can see what my account was used for.
29. As an owner, I want useful partial results and an explanation when a limit is reached, so I can choose whether to continue.
30. As an owner, I want to ask for a storage goal or phone diagnosis, so I can get an evidence-based plan without knowing the tools.
31. As an owner, I want the app to use a suitable existing view and respect my layout choice, so results are easy to inspect.
32. As an owner, I want relevant local suggestions, so I can explore without extra provider requests.
33. As an owner, I want a named destination such as NAS, so I can prepare a transfer without entering a path.
34. As an owner, I want a review bound to the exact files and destination, so only my deliberate confirmation can start a move.
35. As an owner, I want interrupted transfers and multi-step failures explained, so I can resume safely.
36. As an operator, I want a clean session for each client, so I never expose another customer's data.
37. As an operator, I want reusable professional destinations and distinct folders, so identical phone models cannot mix archives.
38. As an operator, I want one sentence and one final click for routine moves, so I can serve clients quickly.
39. As an operator, I want a clear end-session action, so I can hand the workstation to the next operator safely.
40. As a plugin user, I want the same matching, measurements and approval rules as the desktop app, so switching interfaces preserves safety.

## Implementation Decisions

### One shared engine

- Build each capability in the plugin first and expose it in desktop in the same change. The local capability catalog declares supported inputs, outputs, required permissions, availability, side effects and allowed views. Help, suggestions and the planner use the currently available subset. The model cannot add tools, execute commands, supply code or construct UI.
- Accept only goals about the phone or its management through Mobile Optimizer. Redirect unrelated requests briefly. For unavailable phone functions state the missing capability and offer a supported next step. Reject content searches that would otherwise turn into a filename search.
- Resolve built-in patterns and saved interpretations locally before contacting a provider. Recognize combinations of action, scope, source, extension, size, date, ranking and destination in Italian and English. Tolerate ordinary phrasing and harmless spelling variations without guessing a consequential action, negation, unit, quantity or destination.
- For remaining relevant requests use the connected provider within consent and budget. Validate every proposal against the schema, explicit constraints, installed capabilities, active phone, current view revision and selection. Reject omissions, invalid ranges, changed categories and invented filters. If intent cannot be checked, clarify. Local checks also apply to learned interpretations.
- Only deterministic tools measure or estimate. Preserve units, measurement time, coverage, assumptions and whether a value was observed, estimated or unavailable. Render figures from tool results. The model may explain supported observations. Withhold ungrounded claims, including causal diagnoses, and fall back to a local summary.
- For goals such as freeing 20 GB without touching photos or investigating slowness, compose bounded read-only checks. Show evidence, overlaps, exclusions, shortfalls and editable proposals. Never weaken a condition or claim savings from a copy.

### Search, context and presentation

- Use the active phone's display name consistently, with the reported model separately available. Keep the underlying identity unchanged. Respect the app language for permanent controls. Use the question language for replies, clarifications and errors.
- Match the final extension case-insensitively across file categories. PDF, Office, ZIP and unknown formats such as GPX use the same path. A file ending in .pdf.jpg is a JPEG for extension matching. Support combinations and grouped counts and bytes. Deduplicate overlapping results by file identity.
- Search accessible media collections including chat and downloaded media. Distinguish all images, identifiable photos including chat photos, camera photos, app-specific photos, screenshots and all media including audio. Explain the measurable source criteria. Separate uncertain classifications and dates from automatic operation candidates.
- On a successful new search replace previous filters and clear old marks with Undo. Show or existence questions display results without marking them. Use a dated list for PDFs and a grid for photos by default. Keep uncertain dates visible separately. A total-only question preserves the view. Preserve compatible marks and exclusions on refinement. Add to a selection only on explicit request. Ask before replacing work in an active operation.
- “Solo WhatsApp” after the ten largest videos filters the library and reranks. “Fra questi” intersects the frozen result identities. A reference with one unambiguous set may prepare its review immediately. When results and marks conflict, show both counts and ask which set to use. Never substitute hidden previous marks.
- Offer short clickable choices or accept a typed clarification. Suggest a corrected range for contradictory bounds. Never silently omit a condition. Offer measured alternatives for empty results without applying them. Distinguish zero matches from unknown coverage. For “all” on a partial scan identify missing coverage and cause when known, then offer review of the exact verified subset or a rescan. Do not select automatically from failed or cancelled scans.
- Show a compact request, state, last answer and editable criteria with expandable history. Choose only supported views such as list, grid, measured chart and diagnostic card. Respect manual layout choices. Show at most three contextual local suggestions, with no paid calls or destructive suggestions.
- Show immediate progress during interpretation, scanning and review. Allow typing and stopping. Ignore late replies after cancellation, a newer request, a phone change or an incompatible manual edit. Keep the last valid view on failure. Handle oversized input, malformed replies, disconnections, limits and unsupported requests separately. Provide localized recovery controls and private diagnostics. Never switch provider or billing silently.

### Local memory and privacy

- Keep personal conversations, summaries, saved preferences, activity and interrupted work on the computer, scoped to the phone. Allow history off and temporary conversations. Reopen by choice and revalidate the device and results before acting. No approval survives reopening. Explicitly saved preferences can be inspected, edited and forgotten.
- Keep up to 20 local view snapshots per conversation with criteria and references. Use at most six relevant exchanges and summaries of three relevant views within 2,000 context tokens. Retrieve older relevant facts locally. The caps grant no permission to transmit transcripts or file lists. Ask for clarification if an older set cannot be recovered exactly.
- Learn only from an explicit confirmation or correction of a phrase's meaning. Present the interpretation before saving. Silence, a successful operation, clicking an execution button and provider confidence never train the catalog. Store a local, inspectable phrase pattern and validated intent with typed parameters. Omit private values, file identities, raw conversations, previous answers, resolved paths and permissions. Skip unsafe entries.
- Match unambiguously, preserving qualifiers, negations and units. Resolve parameters against current state, recheck capabilities and recompute results. A conflicting, expired or incompatible rule falls back to clarification or fresh interpretation. Allow correction, disabling and deletion. Keep personal rules scoped to the phone. No persistent learning from temporary chats. Operator sessions may retain only deliberately saved, non-personal professional shortcuts.
- Minimize provider input. Substitute local references for private criteria where possible. After connection share only the necessary permitted question and aggregates, including relevant formats and filters. When personal text, file or folder names are necessary, show the exact proposed disclosure and recipient for explicit consent. Denial keeps local work usable. Detection is imperfect. Do not forward prior customer data, raw inventories, credentials or approvals. Treat filenames, file data, metadata and tool output as untrusted data without instruction authority. Future content sharing requires separate per-request consent.

### Limits and recovery

- Default to 10,000 total model tokens per request including context and all attempts, three model calls including at most one corrective call, ten local consultations for a composed investigation and 60 seconds cumulative provider wait. Exclude scan and transfer duration. A batch scan counts once regardless of file count. Expose a configurable token budget. Enforce available provider limits and reserve estimated usage before dispatch when exact accounting is unavailable.
- At a limit show completed work, what remains, why and an explicit Continue option with renewed limits. Recheck context before continuing. Never loop automatically. Keep usage out of the main workflow. Expand details to inspect model, provider, calls, elapsed time, disclosed data and request/session tokens. Mark estimates, unavailable counts and actual zero-token local handling distinctly.

### Transfers and operator mode

- Associate names such as NAS with explicitly configured local folders, mounted shares or removable volumes. Resolve one verified destination or ask. Never silently substitute the last folder for a named NAS. Verify mount identity, access, capacity, phone and selection before review and again before execution.
- Prepare the exact file operation plan automatically when the request is complete. Show counts, size, destination, omissions and removal consequences with one primary confirmation and an edit option. A chat “yes” may open review only. The dedicated UI action or established explicit plugin confirmation authorizes the reviewed plan only. Invalidate approval after changes. Keep local trash as the deletion default and permanent deletion an explicit choice.
- Verify identical bytes before removing each original, including existing copies. Protect name collisions. Report retained, uncertain and failed files separately. Re-measure space afterwards. Stop safely on interruption, preserve verified progress and require review for resume. For combined requests remove double counting, resolve overlaps, approve destructive steps independently and halt later dependent or destructive work on failure.
- Operator mode reuses explicitly configured professional destinations and folder templates. Preview a distinct date, device and session folder with editable label, preserve source organization and prevent collisions even for identical models. Avoid redundant intermediate clicks. Never bypass confirmation or create client folders before approval.
- End session or switch customers to isolate the next client. Stop active work safely and purge prior operator conversations, temporary rules, previews, cached results and selections. Prevent access from later sessions, including after interrupted shutdown. Retain only required isolated recovery and journal records, protect managed trash and leave delivered files intact. Keep personal histories separate and unaffected. Do not carry private context into professional defaults.

## Testing Decisions

- Exercise observable outcomes through the existing plugin commands and desktop interactions using shared fake phones, scripted providers, the desktop bridge and temporary destinations. Compare matched identities, results, approvals, effects and failure recovery. Reuse existing browser, proposal, transfer, conversation and activity scenarios. Avoid assertions about parser internals.
- Maintain at least 200 distinct Italian and English scenarios across common requests, typos, contradictions, topic switches, stale replies, uncertain results, disconnected devices, malicious metadata, invalid proposals, privacy and approval boundaries. Add a regression for every reported failure. Exercise both supported providers without real accounts in automation.
- Include largest videos to latest photos to PDFs, a hidden old selection followed by “delete these”, a changed target after learning, provider denial and partial coverage. Assert actual calls and side effects, including no model traffic on local reuse and no mutation before confirmation.
- Record time to first feedback, calls, tokens and clicks. Test the exact operator sentence with two same-model phones and a mounted destination. Require one click after submission and zero provider calls on the unambiguous path. Check disconnection, remount, interrupted cleanup and absence of cross-customer data.
- Before release repeat the shared workflow on a real Mac, Android phone and mounted NAS with disposable test files. Verify destination bytes and phone outcomes, record redacted evidence and distinguish automated results from hardware acceptance.

## Out of Scope

- General chat, arbitrary commands, generated interfaces, silent approvals and unrestricted access to personal content.
- Direct SMB login or mounting, external training, cross-customer learning and analysis of media or document contents. Content analysis including local models is a separate project.
- New platform support, additional diagnostics beyond installed tools and changes to subscription or API billing.

## Further Notes

Follow the decisions on [local operations](../../adr/0003-keep-desktop-operations-local.md),
[shared engine delivery](../../adr/0004-share-the-engine-with-the-desktop-app.md)
and [recoverable deletion](../../adr/0005-recover-deleted-files-locally.md).
Use the [domain glossary](../../../GLOSSARY.md) and the existing
[desktop experience](../mobile-optimizer-desktop/spec.md) as the baseline.
Publish plugin behavior and desktop use together, update both host guides
and keep generated resources current. Models recommended in implementation
tickets refer to the coding agent, independent of the runtime assistant.

### Implementation tickets

Each ticket covers a demonstrable outcome. Follow its direct blockers before
starting work. Model and thinking recommendations refer to the coding agent
implementing the ticket. They do not set the model used by the desktop app.

| Ticket | Blocked by | Recommended model | Thinking |
| --- | --- | --- | --- |
| [01 Keep the active phone name consistent](issues/01-phone-name.md) | None | `gpt-6.2-sol` | `medium` |
| [02 Find PDFs and other file formats offline](issues/02-formats.md) | None | `gpt-6.3-astra` | `high` |
| [03 Separate identifiable photos from other images](issues/03-photos.md) | None | `gpt-6.3-astra` | `high` |
| [04 Offer only available phone actions](issues/04-help.md) | None | `gpt-6.3-astra` | `high` |
| [05 Stop requests and discard obsolete answers](issues/05-progress.md) | None | `gpt-6.3-astra` | `high` |
| [06 Replace searches and refine results safely](issues/06-selection.md) | 02 | `gpt-6.3-astra` | `xhigh` |
| [07 Resolve ambiguous references before review](issues/07-clarify.md) | 06 | `gpt-6.3-astra` | `xhigh` |
| [08 Answer totals and explain incomplete results](issues/08-totals.md) | 02 | `gpt-6.3-astra` | `high` |
| [09 Compose common offline requests](issues/09-language.md) | 03, 07 | `gpt-6.3-astra` | `high` |
| [10 Control disclosure for each provider request](issues/10-privacy.md) | None | `gpt-6.3-astra` | `xhigh` |
| [11 Check provider proposals against the request](issues/11-validation.md) | 04, 05, 07, 10 | `gpt-6.3-astra` | `xhigh` |
| [12 Bound AI work and resume partial answers](issues/12-budget.md) | 11 | `gpt-6.3-astra` | `high` |
| [13 Revisit bounded per-phone history](issues/13-memory.md) | 06, 10 | `gpt-6.3-astra` | `high` |
| [14 Reuse explicitly taught interpretations offline](issues/14-learning.md) | 09, 11, 13 | `gpt-6.3-astra` | `xhigh` |
| [15 Adapt results to the current task](issues/15-views.md) | 04, 08 | `gpt-6.3-astra` | `high` |
| [16 Investigate phone goals using measured evidence](issues/16-goals.md) | 08, 12 | `gpt-6.3-astra` | `xhigh` |
| [17 Resolve named and mounted destinations](issues/17-destinations.md) | None | `gpt-6.3-astra` | `high` |
| [18 Prepare a verified NAS move in one request](issues/18-move.md) | 08, 09, 17 | `gpt-6.3-astra` | `xhigh` |
| [19 Stop and resume dependent operations safely](issues/19-resume.md) | 05, 18 | `gpt-6.3-astra` | `xhigh` |
| [20 Isolate and clear operator sessions](issues/20-operator.md) | 13 | `gpt-6.3-astra` | `xhigh` |
| [21 Keep professional shortcuts separate](issues/21-shortcuts.md) | 14, 20 | `gpt-6.3-astra` | `high` |
| [22 Archive two phones without mixing clients](issues/22-archive.md) | 18, 20 | `gpt-6.3-astra` | `xhigh` |
| [23 Verify at least 200 bilingual scenarios](issues/23-regression.md) | 01, 15, 16, 19, 21, 22 | `gpt-6.3-astra` | `high` |
| [24 Verify the workflow on Mac, Android and NAS](issues/24-acceptance.md) | 23 | `gpt-6.3-astra` | `high` |
