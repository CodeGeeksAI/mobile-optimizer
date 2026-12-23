# Desktop cleanup, apps and diagnostics

**Status** — Design approved, including the [copy and move review](transfer-review.md)
and [transfer performance requirements](transfer-performance.md).
The implementation and [automated parity checks](issues/30-parity.md)
cover tickets 01–30. [Physical acceptance](issues/31-live-acceptance.md)
is partial. It records the measured NAS timings, recovery checks and
the remaining host and desktop verification.

The [capability matrix](matrix.md) describes the starting point at `31ae672`.
This work extends the [initial desktop scope](../mobile-optimizer-desktop/spec.md#out-of-scope).
The decisions below describe intended behavior.

## Owner experience

A person who wants to free space or understand a slow phone should be
able to decide what to do without knowing package names, shell commands
or Android internals. Before approving a change, the owner must be able to
tell what will change, what they may lose and what they can recover.

### Navigation and overview

Add only Apps and Diagnostics to the sidebar. Keep the goal field in place
and reuse the [desktop visual language](../mobile-optimizer-desktop/storage-ring.md#reading-order-and-layout),
including light and dark appearances, Italian and English, familiar cards,
icons, spacing and contextual reviews.

| Location | Italian label | Purpose |
| --- | --- | --- |
| Overview | Panoramica | Keep the current phone and capacity visible. Add a compact summary of battery condition, temperature, available memory and local suggestions. Open the relevant detail from each indicator. |
| Storage | Spazio | Keep the existing report and add Cleanup (Pulizia) as an internal view. |
| Files | File | Retain browsing, individual selection, verified copies and moves, deletion and recovery workflows. |
| Apps | Applicazioni | Review installed and preinstalled apps, space and usage. Explain and review changes one app at a time. |
| Diagnostics | Diagnostica | Offer Health (Salute), Performance (Prestazioni) and History (Storico) within the same section. |
| Activity, Computer trash and Settings | Attività, Cestino locale e Impostazioni | Keep existing entry points for history, recovery and preferences. |

### Understand each result at a glance

Start with the finding, its practical consequence and one useful next step.
Offer technical details in place, without a separate expert mode. For
example, an owner can see available memory and open the list of processes using
the most memory. The expanded view explains swap and process-level figures.
Keep loss, recovery limits and warnings visible before confirmation.

Use graphics when they help the owner compare, locate or interpret a value.
Follow the existing [Overview](../../../desktop/src/Overview.tsx) and
[Storage rankings](../../../desktop/src/StorageRankings.tsx) patterns.

| Owner question | Visual treatment |
| --- | --- |
| How much is available? | Keep the capacity bar in Overview and the existing capacity ring in Storage. Pair quantities with a clear label and unit. |
| Which groups or apps occupy the most space? | Use tinted category icons, aligned numbers and short horizontal bars scaled to the largest comparable row. Distinguish cached estimates from measured sizes. |
| Does anything need attention? | Pair an icon with a short status, reading and explanation. Keep missing readings distinct from zero and healthy readings. |
| What changed? | Show before and after values together with the same unit and scale. Preserve both timestamps. Avoid ranking an isolated CPU dip as a speed improvement. |

Use the [shared theme](../../../desktop/src/style.css), system typography,
Lucide icons and established spacing. Support keyboard access and visible
focus. Always give the information in text as well as color or shape.
At 900 × 600, keep navigation and actions reachable, wrap long names and
drop decorative bars before hiding values. Check both languages and themes.

### Automatic readings and deliberate analysis

Keep the connection check lightweight. Refresh identity, charge and space
automatically. Also collect battery condition, temperature, available RAM
and time since restart automatically at intervals appropriate to their cost.
Keep these reads independent of the frequent connection check. A missing
reading does not prevent other indicators from appearing. Avoid a single
health score. Charge and battery condition are separate readings.

Run full storage scans, cleanup discovery, app inventories and detailed
process checks only on request. The **Analyze phone** / **Analizza il telefono**
action in Overview starts a [phone analysis](../../../GLOSSARY.md#phone-analysis)
without an AI account. Combine the results in one read-only report. Rank
local suggestions by relevance and link each to its section. Preserve the
report context when the owner returns. Opening a finding never applies it.
Reuse current results for the same phone, session and scope. Opening a
cleanup finding from the report should not trigger another storage scan.
Recheck the reviewed targets before making changes.

### Progress and priorities

Let the owner change sections during analysis. Keep a compact progress
indicator with completed, current and pending checks, a stop control and
a way back to results. Show results as they arrive. Coordinate reads in
the engine to avoid repeated scans or interference with an active change.
Keep incomplete coverage visible if a check fails or the owner stops it.

Rank findings locally by evidence, likely benefit and risk. Lead with up to
three relevant findings and make the complete report easy to open. Explain
the reason and the next step for each. The same rules apply in both hosts
and the desktop.

| Priority | Example | Next step |
| --- | --- | --- |
| Needs attention | High temperature or very low free space | Inspect the measurement and guidance. |
| Recommended | Large regenerable caches | Review the estimate and rebuilding cost. |
| Worth reviewing | Large apps with recorded inactivity | Check use and data before choosing any action. |
| Optional | Empty folders or animation preferences | Explain the effect without promising a speed-up. |

## Operations in scope

### Device details, storage and guided archiving

Offer manufacturer, Android API level, patch date and ADB version in
expandable details. Allow a folder and ranking length in Storage. Preserve
the full shared-storage scan and top 20 as defaults.

Offer guided photo and video archiving from Files with source folders,
media kind, cutoff year and minimum size. Make the default DCIM, Pictures
and Movies scope explicit. Show counts and bytes by year with comparison
bars. Keep the choice of copying or moving separate from these filters.
Use the [folder organization rules](transfer-review.md#folder-organization)
to preview the actual planned paths without a mandatory setup step.
Copy, Move and Offload share one global [duplicate search setting](transfer-performance.md#shared-setting).
It defaults to off in desktop and the plugin. Always check the planned
target and verify the bytes. Show the [current phase](transfer-performance.md#progress-and-timings)
immediately and keep the timing breakdown in Activity.

### Cleanup

Explain the reason, size, item count where available and handling of each
[cleanup group](../../../GLOSSARY.md#cleanup-group). Keep personal items
unchecked when presenting suggestions. Preserve individual exclusions.
Follow [ADR 0006](../../adr/0006-recover-personal-files-during-cleanup.md).

| Group | Typical items | Review and effect |
| --- | --- | --- |
| Regenerable files | App caches and generated thumbnails | Explain that apps may need to rebuild them. Clear directly after confirmation. |
| Files to review | Temporary files, installers, gallery bins | Inspect contents. Default to verified local trash for recoverable files. |
| Personal content | Photos, videos, audio and WhatsApp sent media | Offer preview, individual selection, verified local trash or verified archiving. Require explicit media approval for deletion. |

For temporary files with no media identified, show the full scanned count
and bytes with direct local trash and permanent deletion choices. Individual
selection is optional and narrows the scope. Choosing a mode starts a
read-only check of the exact set. Confirm once with a button naming the
action and count. Keep the irreversible warning for permanent deletion.
Show progress during both verification and execution, distinguish processed
from removed, then clear stale selections and refresh the affected views.
Personal media still requires separate explicit approval.

Show empty folders separately. Removing them requires confirmation and
does not reclaim file bytes. Keep permanent removal a deliberate choice.
A missing or full trash volume cannot change the approved deletion mode.

### Apps

Provide one searchable, sortable list and a contextual detail view.
Offer All, Unused and Preinstalled filters. Start the editable Unused
criterion at 60 days. Keep apps with no recorded use in a separate group.
Explain the limits of Android's usage history and cached size estimates.
Show a recognizable name when available, with the exact package in details
and confirmation. Show app size, data, cache and last recorded use.

| Preinstalled app status | What the owner sees |
| --- | --- |
| Removal tested | Purpose, evidence and the option to review removal. |
| Removal untested | Explicit warning and additional details before review. |
| Protected | Disabled action and reason. Protection overrides suggestions. |
| Unclassified | Available facts without an automatic removal suggestion. |

Explain removal from the primary Android profile, uninstalling an
owner-installed app and [resetting app data](../../../GLOSSARY.md#app-reset)
separately. Review one app at a time and recheck protections before acting.
Offer [restore app access](../../../GLOSSARY.md#restore-app-access) from
Activity when the original phone and factory copy permit it. Explain that
deleted data stays lost. The plugin owns the new reviewed operation.
Keep raw journal commands out of the execution path.

### Performance and health

Show memory, swap, processor load, the busiest processes, temperature and
animation settings. Suggest actions justified by measurements and keep
supported actions available manually. Explain closing cached background
apps, trimming app caches, changing animation scales and recompiling apps
in everyday language, including temporary effects, costs and reversibility.

After each approved optimization, automatically repeat the relevant checks.
Show unchanged or worse readings as well as possible improvements. If a
reading is missing, show the gap. A change in values alone cannot establish
that the operation caused it.

Health includes battery condition, temperature, free space, days since
restart and Android patch date and age. Defer verified boot, bootloader,
accessibility services, wireless debugging and install-source checks to
the separate security discussion. Leave the existing CLI report available.

### Diagnostic history

Save in-depth results and optimization comparisons locally for the active
phone. Exclude routine automatic refreshes. Follow the
[offline report rules](../../desktop.md#without-a-connected-phone) and keep operator
sessions isolated. Distinguish [diagnostic history](../../../GLOSSARY.md#diagnostic-history)
from the Activity journal of confirmed operations. Historical answers
must identify measurement times and explain missing or incomparable data.

Provide History alongside Health and Performance in Diagnostics. Show
free space, battery temperature, available memory and CPU use in a table
for 7, 30 or 90 days or a custom range. Give each reading its own row
with local date and time, mark missing values and label paired readings
before and after each optimization. Make the default 90-day
retention period for diagnostic history adjustable. Keep aggregates
available offline. This period does not govern trash, activity or conversations.

## One goal across sections

Follow [local operations](../../adr/0003-keep-desktop-operations-local.md),
[the shared engine](../../adr/0004-share-the-engine-with-the-desktop-app.md)
and [structured requests](../structured-requests/spec.md). Manual controls
work without AI. A local rule or optional AI interpreter can propose what
the owner means. The plugin resolves targets, checks protections, measures
results, computes estimates, prepares reviews and applies approved changes.
Only dedicated confirmation controls can authorize a reviewed action.

- For “Free 10 GB without touching photos”, respect exclusions across
  files, cleanup and apps. Count an installer once even if two views find
  it. Trimming app caches is one operation whether reached from Cleanup
  or Performance. Keep estimates separate from measured free space and
  explain any shortfall.
- For “Why is my phone slow?”, combine relevant health, performance and
  storage readings. A single [performance sample](../../../GLOSSARY.md#performance-sample)
  cannot establish a cause. Offer a specific next check or review.
- For “Which apps haven't I used in six months?”, open Apps with the
  criterion visible. Missing usage records cannot establish six months of
  inactivity. Opening results grants no permission to remove an app.

### Build and review an optimization plan

Use the same editable [optimization plan](../../../GLOSSARY.md#optimization-plan)
for a typed goal and a manual selection. Show a progress bar for the
estimated contribution toward the target, each included or excluded
action, its estimate and any remaining gap. Update after every edit.
For a 10 GB goal with 8.2 GB selected, show 1.8 GB remaining. A copy
contributes zero. Do not silently include additional actions to close a gap.
Reviewing the combined plan grants no blanket permission to execute it.

### A common review for every change

Use the same compact review for copy, move, deletion, cleanup, app changes,
optimizations and recovery. Identify the affected items, destination or
change, consequences and any limit on recovery. Show a fact once. Let the
primary button name the action and its scope. Keep Edit and Cancel within
reach. Omit irrelevant fields and keep secondary information in Details.

Show warnings only when they affect this decision. Keep loss, uncertainty
and blocking conditions visible. Use the same review whether the owner
started with a manual control, a suggestion or a typed request.

| Effect | Confirmation |
| --- | --- |
| Read-only check or navigation | None. |
| Copy or move | Show the [compact transfer review](transfer-review.md#compact-review) and confirm the exact set. |
| Restore a file, app access or prior settings | Show the target and what can be recovered. Confirm the specific restoration. |
| Close cached apps or trim app caches | Simple confirmation explaining the effect of the chosen action. |
| Change animation settings or recompile apps | Preview the change and cost. Confirm the specific action. |
| Move files to local trash | Review the exact files and recovery location. Confirm once for that set. |
| Uninstall or reset an app | Confirm one app at a time with an explicit data-loss warning where applicable. |
| Delete permanently | Dedicated irreversible confirmation with no recovery copy. |

Avoid repeated prompts for items in the same reviewed group with the same
consequences. Preserve independent approvals across actions, revalidate
after edits and stop dependent work on failure. A conversational “yes”
can open review only.

### Activity and recovery

Record confirmed changes in Activity and recheck affected measurements
when available. Offer restoration of the previous animation scales and
eligible preinstalled app access through structured, reviewed engine
operations on the original phone. Link recoverable files to Computer
trash and moved files to their destination. Label cache clearing, app
resets and permanent deletions as irreversible. Never execute strings
stored in the journal.

### Privacy

Preserve active phone and customer session boundaries. Resolve app names,
processes, app usage history, paths, filenames and device identifiers
locally. For an authorized explanation, send only necessary aggregates
such as memory, CPU, temperature and estimated space within the existing
[disclosure rules](../intelligent-assistant/spec.md#local-memory-and-privacy).
Any permitted personal disclosure requires separate, explicit consent.
Refusal leaves manual controls and local analysis usable.

## Acceptance scenarios

Use simulated phones and fictional data. Compare the shared engine's
targets, measurements, approvals and outcomes with both manual and typed
desktop flows. Run in Italian and English, with both themes and at the
minimum window size. Keep physical-device acceptance separate.

| Scenario | Expected result |
| --- | --- |
| Connect a phone with an unavailable temperature reading, then start analysis offline | The reading stays unavailable. No model is contacted. Full scans start on request. |
| Stop analysis while viewing another section, then change phones | Completed checks stay scoped to the first phone. Late results cannot populate the second phone. |
| One installer and the same cache appear in multiple views | The combined estimate counts each once. Removing an action updates the shortfall. |
| Exclude a sent photo, then disconnect the trash drive | The exclusion persists. No permanent deletion or unverified removal takes place. |
| An app lacks usage history or becomes the active keyboard after review | Unknown usage stays separate from confirmed inactivity. The engine blocks a newly protected target. |
| Restore access to a preinstalled app | The original phone and eligible factory copy are checked. The review explains that lost data stays lost. |
| An optimization gives worse or incomplete readings | Show comparable values, gaps and dates. Preserve the journal independently of diagnostic retention. |
| Transfer a small file to a large archive | Apply the [same search policy and progress checks](transfer-performance.md#acceptance-checks) across desktop and CLI. |
| Request a transfer by typing or selecting files | Both paths follow the same [transfer scenarios](transfer-review.md#acceptance-scenarios). |

## Implementation tickets

[Ticket 01](issues/01-duplicate-search.md) covers the default search
policy for large destinations. The index lists direct prerequisites.
Tickets 30 and 31 separate automated coverage from evidence on actual
hardware.

The model and thinking level are recommendations for the coding agent
working on each ticket. They do not configure the in-app assistant.
Each ticket explains its recommendation.

### Delivery rules

- Follow [the repository contract](../../../CLAUDE.md) and [ADR 0004](../../adr/0004-share-the-engine-with-the-desktop-app.md).
  Extend the deterministic engine first and deliver the corresponding
  plugin workflow and desktop behavior together. Preserve CLI compatibility
  except for the explicitly agreed default changes. Use structured reports
  and named bridge operations. Keep device decisions in the engine.
- Exercise each ticket's observable behavior with synthetic data in the
  affected engine, bridge and UI tests. Check IT/EN, both themes, keyboard
  access and relevant failure or recovery states. Keep confirmation,
  per-phone journals, privacy and operator isolation intact.
- Update the applicable command guides and both README editions together.
  Regenerate Codex resources from their sources when needed. Run the
  repository checks before committing and record the actual evidence
  in the ticket. Reserve live verification for authorized checks.

### Ticket index

| Ticket | What it delivers | Blocked by | Recommended model | Thinking |
| --- | --- | --- | --- | --- |
| [01 Skip recursive searches by default for Copy and Move](issues/01-duplicate-search.md) | An owner can copy a small file to a large NAS without enumerating its contents, or explicitly enable discovery of renamed copies. | None | `gpt-6.3-astra` | `xhigh` |
| [02 Apply the shared search setting to Offload](issues/02-offload-search.md) | A person archiving media through either plugin host gets the same duplicate policy as a desktop transfer, including when keeping originals. | 01 | `gpt-6.3-astra` | `xhigh` |
| [03 Show the active transfer phase immediately](issues/03-transfer-progress.md) | An owner sees what is happening even when checking one file takes longer than copying it. | None | `gpt-6.3-astra` | `high` |
| [04 Explain transfer time in Activity](issues/04-transfer-timings.md) | An owner can expand a transfer to see where time was spent without exposing private paths in timing data. | 03 | `gpt-6.3-astra` | `high` |
| [05 Show where files go before Copy or Move](issues/05-compact-review.md) | The owner can identify the source, planned destination and effect on originals in the existing narrow review panel. | None | `gpt-6.3-astra` | `high` |
| [06 Choose folder organization without an extra prompt](issues/06-folder-organization.md) | An owner can save a layout per phone and destination or change it for one transfer and inspect the resulting paths. | 01, 05 | `gpt-6.3-astra` | `xhigh` |
| [07 Review a photo and video archive by year](issues/07-guided-archive.md) | An owner can choose media, see annual totals and then copy or move the exact reviewed set from Files. | 02, 06 | `gpt-6.3-astra` | `high` |
| [08 Use compact reviews for deletion and recovery](issues/08-change-review.md) | An owner sees the same concise decision when deleting files, recovering a copy or restoring an original. | 05 | `gpt-6.3-astra` | `high` |
| [09 Show useful device details in Overview](issues/09-device-details.md) | An owner can expand the active phone details without reading the full Doctor report. | None | `gpt-6.2-sol` | `medium` |
| [10 Choose a storage folder and ranking length](issues/10-storage-scope.md) | An owner can inspect a specific phone folder and choose how many large files to display. | None | `gpt-6.2-sol` | `high` |
| [11 Inspect cleanup groups from Storage](issues/11-cleanup-groups.md) | An owner can inspect why files are listed for cleanup before selecting anything. | None | `gpt-6.3-astra` | `high` |
| [12 Clear generated thumbnails and empty folders safely](issues/12-technical-cleanup.md) | An owner can remove confirmed regenerable thumbnails and tidy empty folders without touching personal media. | 08, 11 | `gpt-6.3-astra` | `xhigh` |
| [13 Review individual cleanup files and preserve recovery](issues/13-recoverable-cleanup.md) | An owner can keep a single sent photo, archive a selection or safely reclaim space with local trash. | 08, 11 | `gpt-6.3-astra` | `xhigh` |
| [14 Find large and unused apps in one list](issues/14-app-inventory.md) | An owner can search apps, compare their storage and see when Android last recorded use. | None | `gpt-6.3-astra` | `high` |
| [15 Review and uninstall one app](issues/15-app-removal.md) | An owner can remove an installed app or remove access to a factory app from the primary profile after seeing the consequences. | 08, 14 | `gpt-6.3-astra` | `xhigh` |
| [16 Explain and confirm a single app reset](issues/16-app-reset.md) | An owner can clear an app's local data while understanding that the app stays installed and its old state cannot be restored. | 08, 14 | `gpt-6.3-astra` | `xhigh` |
| [17 Restore access to a removed factory app](issues/17-restore-app.md) | An owner can restore eligible preinstalled app access directly from Activity without typing a command. | 15 | `gpt-6.3-astra` | `xhigh` |
| [18 Show a lightweight phone summary and Health report](issues/18-health.md) | The owner sees useful readings in Overview and opens Health for explanations without running expensive checks on connection. | 09 | `gpt-6.3-astra` | `high` |
| [19 Inspect memory and CPU in Diagnostics](issues/19-performance.md) | An owner can investigate a slow phone using measured information and inspect the busiest processes on demand. | 18 | `gpt-6.3-astra` | `high` |
| [20 Clear app caches once from Cleanup or Performance](issues/20-cache-trim.md) | An owner can review the same global cache action from either view and see what actually changed. | 08, 11, 19 | `gpt-6.3-astra` | `high` |
| [21 Review background cleanup and app compilation](issues/21-background-and-compile.md) | An owner can close cached background apps or start profile-based compilation and see measured outcomes. | 08, 19 | `gpt-6.3-astra` | `high` |
| [22 Change and restore animation speed](issues/22-animations.md) | An owner can choose an animation speed and restore the exact previous settings from Activity. | 08, 19 | `gpt-6.3-astra` | `high` |
| [23 Compare dated readings in diagnostic History](issues/23-diagnostic-history.md) | An owner can inspect trends and compare optimization results on a disconnected profile. | 19 | `gpt-6.3-astra` | `high` |
| [24 Run a complete phone analysis from Overview](issues/24-phone-analysis.md) | One action produces a read-only report across storage, cleanup, apps, health and performance without an AI account. | 11, 14, 19 | `gpt-6.3-astra` | `xhigh` |
| [25 Prioritize up to three useful findings](issues/25-suggestions.md) | An owner sees the most relevant findings first, understands the reason for each and can open the full report. | 24 | `gpt-6.3-astra` | `high` |
| [26 Build a combined plan for a space goal](issues/26-space-plan.md) | An owner can select files, cleanup opportunities and app actions toward one target and see what still needs to be found. | 11, 14 | `gpt-6.3-astra` | `xhigh` |
| [27 Review and apply chosen space-saving steps](issues/27-plan-execution.md) | An owner can follow a combined plan one action at a time and see actual progress toward the goal. | 12, 13, 15, 20, 26 | `gpt-6.3-astra` | `xhigh` |
| [28 Open maintenance views and answer measured questions](issues/28-assistant-views.md) | An owner can ask in Italian or English about apps, cleanup, health, performance or saved diagnostics and see the matching editable view. | 11, 14, 23 | `gpt-6.3-astra` | `xhigh` |
| [29 Turn multi-part requests into editable reviews](issues/29-assistant-plans.md) | An owner can describe a goal, inspect the same proposals as in manual mode and continue with the normal review controls. | 16, 17, 21, 22, 25, 27, 28 | `gpt-6.3-astra` | `xhigh` |
| [30 Verify end-to-end parity and visual usability](issues/30-parity.md) | A maintainer can verify the integrated workflows and see any discrepancy between plugin behavior, desktop controls and interpreted requests. | 04, 07, 10, 29 | `gpt-6.3-astra` | `high` |
| [31 Verify the packaged app, Android and NAS](issues/31-live-acceptance.md) | A release reviewer can distinguish verified behavior on a real Mac and phone from simulated results and unmet prerequisites. | 30 | `gpt-6.3-astra` | `high` |
