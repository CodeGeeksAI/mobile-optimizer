# Mobile Optimizer Desktop for Android

**Status:** ready-for-agent

## Problem Statement

A phone owner wants to make room for a trip, browse a year of WhatsApp
photos or recover a deleted screenshot. Today they must set up command-line
tools, describe the task to an agent or operate the scripts directly, then
reconcile reports, file paths and approvals. A person looking at hundreds
of similar photos needs to see exactly what a request matched. A mistaken
assumption about the phone, date or destination can cost them an original.

## Solution

Ship a macOS application for Android over USB alongside the existing plugin.
The owner sees connection guidance, storage and files without a terminal or
an AI account. A sentence changes the same view that the owner can edit by
hand. “Show me” opens results, “select” marks files, and “move” prepares
a review. Only the owner can approve a change. The shared plugin engine
checks the reviewed files, verifies transfers and records outcomes.

## User Stories

Stories 1–6 cover setup, 7–17 browsing, 18–30 file operations, 31–41
assistant interactions and 42–46 history and distribution.

1. As a first-time owner, I want to install and launch a Mac app without setting up Python in a terminal, so that I can start unaided.
2. As an owner, I want my Android phone detected whether I open the app or plug it in first, so that I can see when it is ready.
3. As an owner, I want one actionable setup instruction and an automatic retry, so that I can distinguish missing tools, a missing phone and pending authorization.
4. As an owner, I want a clear overview of phone model, Android version, battery and storage, so that I can check the right device at a glance.
5. As a bilingual owner, I want an English or Italian interface with system defaults, a manual override and light and dark appearances, so that the app feels familiar.
6. As an owner of several phones, I want a friendly name and one active phone at a time, so that I cannot use another phone's selection or history.
7. As an owner, I want to see measured free space, usage by kind, heavy folders and large files, so that I can decide what to inspect.
8. As an owner, I want suggestions based on local measurements with no model request, so that I can review likely opportunities offline.
9. As an owner, I want progressive results and explicit coverage gaps across accessible media collections, so that I can start browsing before a large scan finishes.
10. As an owner, I want to combine source, category, name, size and time filters, so that I can find particular files without knowing their paths.
11. As an owner, I want to distinguish screenshots, recordings, camera photos, videos, messaging media, downloads, documents, audio and installers, so that I can browse by intent.
12. As an owner, I want to see and correct the date criterion and review uncertain dates separately, so that an old photo copied recently is not silently misclassified.
13. As an owner, I want to see WhatsApp files for 2026 in a list or grid with an independent preview, so that browsing never forces a selection.
14. As an owner, I want to zoom photos, play videos and audio, read PDFs and see file details, so that I can judge each candidate before acting.
15. As a privacy-conscious owner, I want temporary thumbnails by default with optional reuse and a clear-cache action, so that I control what stays on the computer.
16. As an owner, I want to mark individual files or a matching set and see counts and bytes, so that I can stop at selection or refine it later.
17. As an owner, I want a view change or a narrowing request to preserve my manual exclusions, so that previously rejected files stay out.
18. As an owner, I want a native destination chooser for a local folder, external drive or mounted NAS and optional saved preferences, so that I can reuse a destination safely.
19. As an owner, I want a preview of the phone, exact selection, operation, destination and expected impact, so that I understand what I am approving.
20. As an owner, I want to copy and verify files while keeping originals, so that I can make an archive without losing anything on the phone.
21. As an owner, I want to move a selection only after each copy is verified, so that a failed transfer leaves the original safe.
22. As an owner, I want identical content recognized even under another name and different content protected against overwrites, so that repeat runs are safe.
23. As an owner, I want per-file progress, failures, skipped items and a new space measurement, so that I can distinguish an estimate from the observed result.
24. As an owner, I want to resume after USB or NAS loss with the original phone and storage rechecked, so that I can finish interrupted work safely.
25. As an owner, I want to review and exclude screenshots before deleting, so that only the approved files leave my phone.
26. As an owner, I want verified local trash by default with a choice of storage volume, so that I can reclaim phone space and recover mistakes.
27. As an owner, I want to see trash usage, expiry and retention options, so that I control computer storage and how long private copies remain.
28. As an owner, I want to recover a file to a computer folder without connecting the phone, so that recovery is available when I need it.
29. As an owner, I want a confirmed restore to the original location on the original phone, so that I can reverse a deletion without overwriting a replacement.
30. As an owner, I want an explicit permanent deletion option with an irreversible warning, so that I can deliberately decline a recoverable copy.
31. As an owner, I want one entry point to connect Codex or Claude through supported authorization, so that initial setup is guided and subsequent use is quick.
32. As an owner, I want to prefer an eligible personal subscription and optionally choose my own API key, so that I control billing and avoid silent charges.
33. As an owner, I want an automatic model default and a manual override for future requests, so that I can trade off speed and capability.
34. As an owner, I want request and session usage details, including the actual reported model and data shared, so that I can understand usage and privacy.
35. As an owner, I want my words to navigate, filter, select or prepare a preview, so that I can switch between typing and clicking freely.
36. As an owner, I want follow-ups to respect the current phone, visible filters and manual edits, so that “move those” means the files I see selected.
37. As an owner, I want to undo a proposed selection edit or clarify an ambiguous request, so that I can correct a misunderstanding without losing work.
38. As an owner, I want help reaching a storage goal while respecting exclusions, so that I see a shortfall when the available files cannot meet it.
39. As an owner, I want a combined summary of several operations, so that I can resolve only overlapping files and approve destructive steps independently.
40. As an owner, I want ordinary matching to run locally and private content to require separate sharing consent, so that an AI request does not expose my library.
41. As an owner, I want to continue locally when a provider fails or reaches a limit, so that the current selection remains usable.
42. As an owner, I want a per-phone activity history with outcome and recovery availability, so that I can find what happened yesterday.
43. As an owner, I want dated reports, preferences, recovery and questions about saved results without a phone connected, so that historical data remains useful.
44. As an owner, I want to revisit or delete local conversations per phone and disable conversation history or use temporary sessions, so that I control persistence.
45. As a plugin user, I want the same new capabilities and safeguards in Claude Code and Codex, so that I can keep using either host without the desktop app.
46. As an owner, I want separately installable plugin and desktop packages from the same version, so that I can choose either interface with predictable behavior.

## Implementation Decisions

### Delivery rules for all tickets

- Apply the [shared engine decision](../../adr/0004-share-the-engine-with-the-desktop-app.md) to each shared feature. Deliver the plugin behavior and its desktop use together. Keep presentation-specific interactions in the desktop app.
- Extend the existing simulated scenarios at the user boundary. Keep plugin commands and both host guides in sync and regenerate Codex resources when their source changes. Demonstrate the new interaction in both interface languages. Keep automated tests independent of real accounts and personal media.
- Each ticket lists direct prerequisites. A ready ticket may still have blockers. Start it only after those prerequisites are complete. Hardware evidence is collected in the final acceptance ticket.

### First release and shared behavior

- Build the first desktop release for macOS with Tauri 2, React, TypeScript and a narrow Rust bridge. Package the standard-library Python engine for desktop use. Keep the standalone plugin usable on Python 3.10 and later.
- Develop device capabilities in the plugin first. Surface them through its CLI, Claude Code workflows and generated Codex skills, then the desktop. Use the same engine for classifications, plans, protections and outcomes. Native controls and local media rendering belong to the desktop.
- Keep existing commands and report formats compatible. Expose machine-readable readiness, phone identity, plan references, coverage, progress and terminal outcomes. A translated sentence or process exit code alone is insufficient to identify readiness or success.
- Use the approved D design. Keep Overview, Storage and Files in a light blue sidebar, a persistent goal field, editable criteria and a contextual preview or action summary. Preserve focus and selection across grid and list. Ship Italian and English UI text. Assistants respond in the request language.
- Check prerequisites automatically. Offer guided installation with consent and targeted authorization instructions. Never unlock the phone, synthesize input or change settings as a side effect of reading.
- Keep each phone profile local and separate. A display name is editable. Identity checks use the device, including on reconnect. Ignore late responses belonging to a different profile.
- Publish separately installable artifacts from one version and tag in one GitHub Release. Keep release automation responsible for version changes. Maintain both language guides and generated host resources.

### Find and inspect

- Use [Storage 02 · Anello](storage-ring.md) for the Storage report. Keep device capacity, listed files and Android's cached estimates separate.
- Search accessible shared media, including messaging and downloads. Exclude technical caches, thumbnails and private app storage. Expose unreadable collections, scan progress and partial totals. Count a file matching several categories once. Keep uncertain candidates out of destructive preselection.
- Resolve dates according to the requested meaning. Default to capture metadata then valid filename dates for camera media, acquisition for screenshots, labeled app file dates for messaging media, download dates where available and modification for documents. A file date alone cannot establish message receipt. Give explicit user criteria precedence.
- Show a date range the owner can edit. Interpret the summer 2024 example as June through August. Allow case-insensitive substring and exact filename matches. Use the same criteria from typed requests and controls.
- Load previews for visible items progressively. Keep details usable when a format cannot be rendered. Separate the per-phone preview cache from history, trash and interrupted work.
- Derive automatic review suggestions from measured quantities using local rules. Scanning and opening suggestions consume no model tokens.

### Protect originals and recover

- Keep search results, file selection and file operation plans distinct. A read-only preview fixes the exact files, original phone, operation, destination where applicable and deletion mode. Edits invalidate approval. Reopening history never revives approval. Independent plans must not overwrite one another.
- Apply only after explicit approval and engine confirmation. Recheck source identity and destination, skip changed or missing items, never broaden the reviewed list, preserve private-path protections and use the existing guarded removal path. Report each outcome and journal applied changes.
- Preserve verified archive behavior for photos and videos, including year and month organization. Use SHA-256 to verify each new or existing copy. A matching size alone cannot justify removal. Never overwrite a conflicting file. Copy retains the original. Move removes the original only after verification.
- Pause on disconnect, retain verifiable progress, recheck completed copies and offer Resume on the original phone and destination. Changed plans require fresh review. Keep unverified originals and measure free space again when possible.
- Default deletion to local trash on the computer or chosen external volume. Show its capacity and status. An unavailable or full volume cannot trigger a fallback deletion. Use 30 days by default, with 7, 15, 30, 60, 90 days or manual emptying. Permanent deletion requires explicit media approval and a clear warning.
- Support recovery to a computer folder and a confirmed restore to the original phone and path. The latter is the sole new exception to the device file-write prohibition. Flag that exception in the implementing PR title and update its invariant and tests together.
- Combine estimates without double-counting. Resolve conflicting actions on the same files before approval, retain other choices and confirm destructive operations independently.

### Assistant and persistence

- Use local operations without AI. Connect through supported Codex and Claude integrations. Offer eligible plan access and optional user API billing, with explicit switching only. Detect available clients without importing their secrets. A supported login may require external authorization. Do not equate an installed client or a model listing with entitlement.
- Accept constrained proposals for navigation, search, selection and planning. Validate them locally. Never give the model authority to run arbitrary commands or approve an action. Show the data shared and measure request and session usage when available. Mark missing values unavailable and costs as estimates.
- Explain the prompt boundary at setup. Minimize remote context to the request and relevant aggregates. Resolve recognized literals locally where possible. Keep the inventory, identifiers, paths, thumbnails and media local by default. Require separate consent to share personal content. Decline an unsupported content search without substituting a name match.
- Keep preferences, activity, conversations and progress scoped to one phone. Support inspectable, erasable conversations, history off and temporary conversations independently of the activity journal and saved preferences. Local history controls cannot promise provider-side erasure.
- Support disconnected review with last-measured timestamps. Recovery to the computer needs the trash volume but no phone. Fresh scans, phone changes and restore to phone require the matching ready phone.

## Testing Decisions

Use the same owner-visible scenarios through the plugin and desktop. Assert the returned result, visible selection, actual file effects and recovery record. Avoid testing component internals or exact model prose.

- Extend the existing simulated phone, captured Android reports, isolated optimizer home and CLI tests. Reuse the current wrong-device, dry-run, collision, hash mismatch, refused deletion and repeated transfer cases. Test the command the owner invokes and its resulting state.
- Drive the desktop through the actual bridge and the same scenario fixtures. Compare file identities, counts, coverage, approval boundaries and outcomes with the plugin. Use scripted provider responses for limits, unavailable models, delayed replies, malformed actions and explicit consent. CI must use fictional files and no personal credentials.
- Exercise both host packages, generated skills and guide consistency. Extend existing release tests for aligned versions, independent installs and a failed build or retry.
- Before release run a real macOS and authorized Android USB acceptance pass with disposable media. Check installation, connection guidance, permissions, transfers, interruption, recovery, preview rendering and cross-interface parity. Test supported provider sign-in with authorized test accounts. Record versions, results and gaps without personal data. Simulated success alone cannot establish release readiness.

### Release acceptance examples

| Scenario | Expected observation |
| --- | --- |
| The connection check exits successfully but the phone is unauthorized | The app guides authorization and does not report a ready phone. |
| A collection has 20,000 photos and one unreadable source | The first results remain usable while previews load. The source gap remains visible. |
| Browse WhatsApp 2026, preview a row, mark a photo and change views | Preview alone selects nothing. The same file stays marked. The date source is visible. |
| Exclude July after a manual deselection | The remaining selection reflects both edits. Undo restores the previous selection. |
| Six eligible videos total 20.4 GB and excluding 2023 leaves 7.5 GB toward a 20 GB goal | The UI reports a 12.5 GB shortfall and does not add excluded files. |
| Review 348 screenshots, exclude 10, then create 3 more | At most the approved 338 unchanged files can leave the phone. New arrivals stay untouched. |
| Unplug the NAS during verification | Unverified originals remain. Resume checks the destination and verifies prior successes. |
| Switch phones while an AI response is pending | The second profile receives no stale selection, history, approval or assistant output. |
| A plan reaches its usage limit or the assistant returns an invalid action | No silent API charge or file change occurs. Manual controls remain usable. |
| Reopen a temporary session after restart | Its conversation is absent. Confirmed operations remain in the activity journal. |

## Out of Scope

- iOS, wireless transport and Windows or Linux desktop installers in the first release. Existing plugin host support remains unchanged.
- Dedicated desktop sections for app management, performance, health, security, DNS and general cleanup beyond the agreed file operations.
- General uploads to the phone, automatic destructive approvals, private chat databases, inferred sender identities and unrestricted remote inspection of the library.
- A visual recognition service, a new hosted backend or any guarantee of subscription access that the provider does not support.

## Further Notes

The approved [desktop design](../../desktop.md) includes the interaction examples and integration references. Use the [glossary](../../../GLOSSARY.md) and decisions on [local operations](../../adr/0003-keep-desktop-operations-local.md), [the shared engine](../../adr/0004-share-the-engine-with-the-desktop-app.md) and [local trash](../../adr/0005-recover-deleted-files-locally.md). The design mockups use simulated data. Existing grouped cleanup and offload alone do not provide the selected-file or recovery workflows.

### Implementation tickets

See the [acceptance record](acceptance.md) for the current development build,
local test evidence and the remaining checks before distribution.

Each ticket covers a demonstrable outcome. Follow its direct blockers before
starting work. Model and thinking recommendations refer to the coding agent
implementing the ticket. They do not set the model used by the desktop app.

| Ticket | Blocked by | Recommended model | Thinking |
| --- | --- | --- | --- |
| [01 Open the desktop app and check the phone](issues/01-phone-overview.md) | None | `gpt-6.3-astra` | `high` |
| [02 Guide first connection without a terminal](issues/02-guided-setup.md) | 01 | `gpt-6.2-sol` | `high` |
| [03 Switch and name isolated phone profiles](issues/03-phone-profiles.md) | 01 | `gpt-6.3-astra` | `high` |
| [04 Inspect storage from Overview](issues/04-storage.md) | 01 | `gpt-6.2-sol` | `medium` |
| [05 Browse a large collection progressively](issues/05-file-browser.md) | 01 | `gpt-6.3-astra` | `high` |
| [06 Find files by origin, category, name and size](issues/06-categories.md) | 05 | `gpt-6.2-sol` | `high` |
| [07 Search by meaningful dates](issues/07-dates.md) | 06 | `gpt-6.3-astra` | `high` |
| [08 Mark files without starting an operation](issues/08-selection.md) | 05 | `gpt-6.2-sol` | `high` |
| [09 Preview photos and control the thumbnail cache](issues/09-photo-previews.md) | 03, 05 | `gpt-6.2-sol` | `high` |
| [10 Play media and read PDFs on demand](issues/10-media-viewers.md) | 09 | `gpt-6.2-sol` | `high` |
| [11 Open measured storage suggestions offline](issues/11-local-suggestions.md) | 04, 06 | `gpt-6.2-sol` | `medium` |
| [12 Copy the exact selection to a chosen destination](issues/12-verified-copy.md) | 03, 08 | `gpt-6.3-astra` | `xhigh` |
| [13 Move verified files and measure the result](issues/13-verified-move.md) | 12 | `gpt-6.3-astra` | `xhigh` |
| [14 Resume safely after USB or storage loss](issues/14-resume.md) | 13 | `gpt-6.3-astra` | `xhigh` |
| [15 Delete into verified local trash](issues/15-local-trash.md) | 06, 13 | `gpt-6.3-astra` | `xhigh` |
| [16 Confirm permanent deletion explicitly](issues/16-permanent-delete.md) | 15 | `gpt-6.3-astra` | `xhigh` |
| [17 Manage trash space and retention](issues/17-retention.md) | 15 | `gpt-6.3-astra` | `high` |
| [18 Recover a file without the phone](issues/18-recover-computer.md) | 15 | `gpt-6.3-astra` | `high` |
| [19 Restore to the original phone](issues/19-restore-phone.md) | 18 | `gpt-6.3-astra` | `xhigh` |
| [20 Review activity for one phone](issues/20-activity.md) | 03 | `gpt-6.3-astra` | `high` |
| [21 Reopen dated reports without USB](issues/21-offline-reports.md) | 04, 20 | `gpt-6.2-sol` | `medium` |
| [22 Ask Codex about measured storage](issues/22-codex.md) | 04 | `gpt-6.3-astra` | `high` |
| [23 Ask Claude through a supported connection](issues/23-claude.md) | 22 | `gpt-6.3-astra` | `high` |
| [24 Choose models and inspect AI usage](issues/24-usage.md) | 23 | `gpt-6.2-sol` | `high` |
| [25 Turn requests into reversible UI edits](issues/25-text-controls.md) | 07, 08, 22 | `gpt-6.3-astra` | `xhigh` |
| [26 Prepare a transfer from a storage goal](issues/26-storage-goals.md) | 13, 25 | `gpt-6.3-astra` | `high` |
| [27 Review multiple operations without overlap](issues/27-combined-plans.md) | 16, 26 | `gpt-6.3-astra` | `xhigh` |
| [28 Resume private conversations per phone](issues/28-conversations.md) | 21, 25 | `gpt-6.3-astra` | `high` |
| [29 Install a self-contained macOS build](issues/29-mac-installer.md) | 02 | `gpt-6.3-astra` | `high` |
| [30 Stage matching plugin and macOS artifacts](issues/30-release.md) | 29 | `gpt-6.3-astra` | `high` |
| [31 Verify the release candidate on Mac and Android](issues/31-release-acceptance.md) | 10, 11, 14, 17, 19, 24, 27, 28, 30 | `gpt-6.3-astra` | `high` |
| [32 Read free and used space on the capacity ring](issues/32-storage-capacity.md) | None | `gpt-6.2-sol` | `medium` |
| [33 See which files Android could measure](issues/33-storage-measured-files.md) | None | `gpt-6.2-sol` | `medium` |
| [34 Compare file types, heavy folders and large files](issues/34-storage-rankings.md) | None | `gpt-6.2-sol` | `high` |
| [35 Distinguish cached Android estimates from measured sizes](issues/35-storage-android-estimates.md) | None | `gpt-6.2-sol` | `medium` |
| [36 Read and refresh the complete Storage report at any window size](issues/36-storage-report-layout.md) | 32, 33, 34, 35 | `gpt-6.3-astra` | `high` |
