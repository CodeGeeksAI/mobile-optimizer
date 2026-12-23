# Mobile Optimizer desktop

The [macOS development build](../desktop/README.md) uses the same
engine as the plugin. This guide describes the intended experience.
See the [initial scope](features/mobile-optimizer-desktop/spec.md#implementation-tickets),
[maintenance tickets](features/desktop-maintenance/spec.md#implementation-tickets)
and [physical acceptance checks](features/desktop-maintenance/issues/31-live-acceptance.md)
for progress and outstanding verification.
The original interactive prototypes, including mock D, are archived in
Git at `943e630:generated_images/`. Use the running app to verify behavior.

## Where AI helps

In the plugin, a person asks Codex or Claude Code to run a workflow. The
agent interprets the request, calls the local engine and explains the result.
The [standalone scripts](../README.md#use-it-without-an-agent) can also run
directly. The desktop design gives the owner direct controls for the same
engine and an assistant for requests that span multiple steps.

| Task | Local operation | AI assistance in the design |
| --- | --- | --- |
| Connect a phone | Check automatically, show the next setup step and retry. | Explain a persistent problem on request. |
| Understand storage | Measure free space and list files, folders and categories. | Relate the measurements to an owner's goal and suggest options. |
| Browse | Filter and preview matches without selecting any. | Translate a request into filters and explain coverage. |
| Select | Mark files and calculate their total size without preparing an operation. | Refine the selection and preserve manual exclusions. |
| Delete | Preview local trash or permanent deletion and require explicit approval. | Identify candidates and explain the consequences. |
| Copy or move | Present the exact plan for approval, verify each copy and record the result. | Explain the plan and summarize skipped files. |
| Recover | Restore to the original phone or recover to a computer folder. | Explain the available destinations and conflicts. |
| Check the result | Measure free space again and report what changed. | Suggest another option if the owner still needs space. |

Open **Overview** for the selected phone, **Storage** for usage and cleanup,
**Files** for browsing and archiving, **Apps** for installed software and
**Diagnostics** for health, performance and past readings. **Activity** records
confirmed actions. **Computer trash** holds recoverable files.

**Analyze phone** runs the five local checks in sequence. Reuse readings
across sections and show any gaps. **Plan to free space** accepts a target,
keeps exclusions and lets the owner select individual actions. Show each
operation in the same review used in its own section. Present any change
in measured free space separately from estimates for remaining choices.
See the [maintenance specification](features/desktop-maintenance/spec.md)
for priorities, recovery and interrupted operations.

Start on macOS with guided installation, native file selection, light and dark appearances and
one prominent action per step. Show a specific remedy for a known problem.
If the phone is missing, guide the owner through possible causes one at a
time. See the [connection check](../GLOSSARY.md#connection-check) and
[local execution decision](adr/0003-keep-desktop-operations-local.md).

## Automatic suggestions and language

Use the shared engine to group measured results by category and size.
For example, “348 screenshots occupy 1.4 GB” opens those screenshots
for review. Show the measured size separately from any estimate of space
that an approved operation might reclaim. A large file is not evidence that
the owner wants to delete it. Label partial counts and omit empty suggestions.

A [local suggestion](../GLOSSARY.md#local-suggestion) works offline and
uses no model tokens. Connecting a phone, scanning, opening a suggestion
or previewing results must never trigger inference. The owner can ask for
an explanation or describe a goal to the configured assistant.

Ship the desktop interface in English and Italian. Start with the system
language and allow an override in Settings. The assistant follows the
language of the request. Keep the existing plugin command text in English.

## Phones and local history

Use one [active phone](../GLOSSARY.md#active-phone) at a time. Choose
the only connected phone automatically. When several are connected, show
a chooser. Changing phones must never transfer a selection, pending approval,
conversation or assistant request to another phone. A delayed response from
the previous phone cannot update the new phone's view.

Keep one [phone profile](../GLOSSARY.md#phone-profile) per device on the
computer. Let the owner give it a friendly name and show the connection
state or last contact time. Show the label in the sidebar and Overview,
with the reported model beneath it. Clear the label and save to return
to the model. Two phones may share a name. Always verify the
device identity before applying a plan or resuming a transfer.

Keep settings, reports, both histories and transfer progress on the
computer even when the owner chooses an external drive for trash. Scope
the current view, selections, filters and assistant context to the profile.

### Conversations and activity

Save conversations locally per phone so the owner can reopen a discussion
after restarting the app. Let the owner inspect and delete conversations,
disable conversation history or start a [temporary conversation](../GLOSSARY.md#temporary-conversation).
Keep explicitly saved preferences and the activity journal independent of
conversation history. Reopening a conversation cannot reactivate approval
of an old plan. Local history controls apply to this app. A remote request
can still transmit its prompt and relevant context under [privacy](#privacy).
The provider has its own retention policy.

Extend the plugin journal with an activity view for each phone. Let the
owner inspect past outcomes, find recoverable items and ask about changes
over a date range. Only show recovery when the corresponding copy is still
available. Distinguish an observed change in free space from the sum of
file sizes. The existing [journal reader](../plugins/mobile-optimizer/scripts/mobopt/runlog.py)
aggregates all devices. Filter by phone in the engine before returning
records to the UI or preparing an assistant summary.

### Without a connected phone

Let the owner open a profile, inspect past activity and reports, edit
preferences, manage available trash and recover files to the computer.
Label the profile as disconnected and show when each report was measured.
If no report exists, offer to connect the phone for the first scan.

The owner can ask an available assistant about saved results. For example,
an answer about free space must cite the last scan time. A current reading
requires reconnection. Disable fresh scans and phone changes, including
restoration to the phone, until that phone is connected and ready.

### Interrupted transfers

If USB disconnects or a NAS becomes unavailable, pause safely and retain
verifiable progress. Recognize the original phone or destination when it
returns and offer Resume. Recheck the device, destination, selected files
and completed copies first. Keep unverified originals. Any change to the
approved operation requires a new preview and approval.

The current offload engine can recognize complete identical copies on a
new run. Resuming an interrupted job needs a persistent record of the
operation, the destination and the outstanding files. Verify a completed
copy before skipping it. Restart any partial file safely.

Some SMB servers reject both hard links and exclusive renames. In that case
open the final filename with exclusive creation, copy the verified temporary
file, flush it and verify the final bytes before any removal. This path can
require room for a second copy of the largest file. A timestamp change during
verification permits one new full hash check. Any mismatch keeps the original.
An interruption may leave an incomplete file. Review conflicts and use a
fresh destination for a new plan if needed. Never overwrite an existing file.

## One workspace for text and direct actions

Keep the conversation in context across sections for the current session.
A follow-up refers to the current phone,
filters, operation and selection, including the owner’s latest manual edits.
Keep this session context separate from explicitly saved preferences.

The desktop app is usable without an AI account. Local requests can
open a cleanup group, filter the app list, inspect current readings or
open a date range in History. When the owner asks for unused apps, keep
missing usage records separate. A question about yesterday must use a
saved reading or say that none is available.

The assistant can navigate, apply filters, change a selection and prepare
a preview. The owner can do the same things directly. Both paths update the
same visible state. A chat reply never confirms an operation. Keep the goal field available across sections so the
owner can ask about storage while viewing files and return to the selection.

A request opens the relevant section and shows editable criteria. Display
the original request separately from the active filters. Show selection
marks on thumbnails and the selected and matching counts. Show destination
and operation only when relevant. Switching between list and grid preserves
the selection. A follow-up such as “exclude July” narrows the current
selection and keeps manual exclusions. Offer undo for the proposed edit.
If the app cannot interpret the request, keep the current selection and
ask a short question.

Use a light blue sidebar, a stable place for the goal and a contextual
summary. The initial sections remain Overview, Storage and Files. Additional
plugin workflows can join the sidebar later without moving the goal field.
Use [saved preferences](../GLOSSARY.md#saved-preference) only when explicitly
requested. Let the owner inspect, change and forget them locally. A missing
preferred disk requires a new destination choice. Changing any part of the
[file operation plan](../GLOSSARY.md#file-operation-plan) invalidates its approval.

## Organize apps (planned)

See the [app organization specification](features/app-organization/spec.md)
for the approved design, delivery plan and acceptance scenarios.

Open **Apps → Organize apps** directly or ask “Group my apps by function.”
Start with the [app drawer](../GLOSSARY.md#app-drawer). Organizing the
Home screen is a separate choice. If the launcher has no separate drawer,
explain this and let the owner choose whether to work on Home.

Show the current layout when available, the editable proposal, preferences
and layout history. Distinguish a proposed grouping from an observed
layout. Detect the active launcher and use a compatibility catalog to
show which features are verified for its version and the selected view.
Offer manual guidance when automatic changes are unavailable.

Include only launchable apps visible in the personal profile. Exclude
hidden and protected apps, work profiles and private spaces. An installed
package alone cannot establish visibility. If visibility is uncertain,
leave the app out of automatic changes and report the gap locally.

### Build and refine a proposal

Start with one [app organization plan](../GLOSSARY.md#app-organization-plan).
Derive groups from the apps present or start with an editable template.
Combine purpose, context, minimalism, frequency or icon color when the
necessary information is available. Last use alone cannot tell how often
an app is used. Explain missing information and leave uncertain matches
in **To classify** for the owner to place or describe.

Avoid single-app folders, combine small groups and split large ones.
Allow frequent apps to stay outside folders and respect the known grid.
For example, “Split Finance into Banking and Payments, but leave Pocket
Ledger where it is” should preserve that placement across later revisions.
Respect [locked placements](../GLOSSARY.md#locked-placement) when editing
icons, folders and pages by dragging or through chat. Save corrections as
preferences for this phone only when asked.

Offer **Generate alternative** on request. Compare proposals by strategy,
folder count, page count when known and apps outside folders. On reconnect,
compare the inventory with the [saved organization](../GLOSSARY.md#saved-app-organization)
and suggest placements for new apps without changing the phone.

### Review and apply a layout

Show the phone, target view, proposed moves, folders to create or rename,
unclassified apps and the status of the original
[layout snapshot](../GLOSSARY.md#layout-snapshot). Let the owner inspect
the individual changes. Require one explicit confirmation for the whole
plan. Any edit or change to the phone, profile, launcher version, view
or starting layout requires a fresh review.

Stop immediately if the connection drops, a call interrupts the operation,
the owner interacts with the phone or a step cannot be verified. Once
the same phone is ready, read the layout again. Show completed, pending
and uncertain changes separately. Offer to keep the current layout,
resume the remaining steps or restore the original layout when feasible.
Both resuming and restoring require a new preview and confirmation.

### Layout history

Keep the ten most recent layouts per phone on the computer. Retain
favorites until the owner removes them. Allow renaming, deleting and
restoring compatible layouts. Protect the records needed to recover an
interrupted operation from both manual deletion and automatic cleanup.
Discard temporary screenshots and raw interface data after analysis.
Keep them out of the activity journal and layout history.

### Delivery order

1. Inventory launchable apps and support [local and optional AI classification](adr/0007-keep-app-classification-local-by-default.md)
   in the shared engine across manufacturers. Use the Samsung One UI Home
   app drawer for the first feasibility study of automatic changes and
   restoration. Verify both on a real device before claiming support.
2. Add the visual editor, alternatives and preferences.
3. Detect the launcher, read supported layouts and guide manual changes.
   If structured data is insufficient, restrict any screenshot capture
   to authorized views. Process images locally. Sending an image to a
   provider requires consent separate from sharing app names.
4. Enable [automatic changes and restoration](adr/0008-require-recoverable-launcher-changes.md)
   only for verified configurations.

## Media search and privacy

Search all accessible media collections by default, including downloaded
and chat media. Exclude technical caches and thumbnails. Show the
[search scope](../GLOSSARY.md#media-search-scope), a source filter and
any coverage gaps. A partial scan must be visible even when it finds no
matches. The current offload defaults of DCIM, Pictures and Movies cover
only part of this scope.

### Dates depend on the search

An explicit date criterion takes precedence. Otherwise choose the basis
that fits the request. Show it as an editable filter, including its source
and any uncertainty. A seasonal expression such as “summer 2024” starts
with June 1 through August 31. Any date range can be edited.

| Search context | Preferred date |
| --- | --- |
| Camera photos and videos | Original [capture date](../GLOSSARY.md#capture-date) from metadata, then a valid date in the filename |
| Screenshots and screen recordings | Date of capture or recording |
| WhatsApp and Telegram | Date associated with the messaging app file, labeled with its source |
| Downloads | Download date when available |
| Documents | Last modification, unless the owner specifies another date |

For the latest photos across all sources, a verified capture timestamp
can stand in for a missing download record. Show the capture as its source.
An explicit download-date query still treats the missing record as uncertain.

For a photo taken in December 2025 and saved as a WhatsApp file dated
January 2026, the two filters legitimately produce different results.
A file date alone cannot establish when someone sent or received a message.
If the owner specifically requests a message date, disclose that limitation.
A modification time alone is uncertain when the request concerns capture
or receipt. Group uncertain candidates separately for review.

### Privacy

Resolve ordinary date and filename filters locally when possible. For
example, “videos with Mare in the name” can use a case-insensitive substring
match and “named exactly Mare” can match the name without its extension.
The assistant can propose structured criteria. The engine validates and
applies them locally.

For a copy or move, keep the operation, file scope and destination on this
computer. For example, “Copy the two heaviest images to NAS” may need help
with “the two heaviest images”. Review just that description before sending
it. If it contains a private or unrecognized term, keep it local. Declining
leaves the request available for editing. **Edit filters** opens the local
editor without applying a search or changing the selection. Only a separate
local check of the returned filters can produce a draft for review.

Explain once during setup that the remote assistant may receive the
request text and necessary aggregates. Names typed into a request can be
personal. Where possible replace recognized literals with local references.
Navigation, filtering and previewing local files require no repeated prompts.
Get separate consent before sharing personal media or documents with an
external service. A request to find videos showing the sea requires content
analysis. If unavailable, explain the limitation and keep the selection.

## Browse and select independently

Build file discovery and operations in the plugin first. Share their results
with the desktop app as described in the [architecture decision](adr/0004-share-the-engine-with-the-desktop-app.md).
Keep these three requests distinct in both interfaces.

1. “Show everything from WhatsApp in 2026” opens read-only
   [search results](../GLOSSARY.md#search-results). Show the date basis,
   source, available categories, count and size. The desktop provides a list
   with a preview pane and a thumbnail grid. Opening a preview leaves checkboxes
   untouched. Browsing alone creates no selection, operation or approval.
2. “Select only the photos” marks the matching photos. Preserve the
   [file selection](../GLOSSARY.md#file-selection) across list and grid.
   The owner can stop here or refine the selection.
3. “Move these to the NAS” prepares a plan for the selected files. The engine
   resolves the destination and checks it before presenting the final preview.

Combine categories such as camera photos, screenshots, screen recordings,
videos, WhatsApp and Telegram media, downloads, documents, audio and APKs.
A file can match several criteria. Count its size once. Keep uncertain
matches separate from preselected candidates for destructive operations.

### Progressive previews

Show the first results as the scan progresses. Keep the list interactive
while loading thumbnails for visible items. A collection of 20,000 photos
must be browsable before all thumbnails are ready. Show progress and make
partial counts clear. Opening a preview never changes the selection.

On request let the owner zoom and navigate images, play video or audio,
read PDFs and inspect file details. If a preview is unavailable, keep the
file details accessible.

Keep preview thumbnails on the computer for the session by default.
Allow the owner to retain them between sessions and to clear them from
Settings. Separate the cache by phone. Clearing it must leave the journal,
recoverable transfers and local trash intact.

## Delete selected files

Include Delete alongside Copy and Move in the first desktop release. For
“select all screenshots and delete them”, show an editable selection before
confirmation. Bind the plan to the phone, exact files and deletion mode.
Keep manual exclusions. Never rerun the filter at execution to add files.
Skip changed files and report missing files and failures separately. Recheck
the preview after any edit. Use the existing guarded removal path and journal.

Default to [local trash](../GLOSSARY.md#local-trash) on the computer.
Allow the owner to choose another folder or an external drive for trash.
Show its location, available space and connection status. If the chosen
location is unavailable, block deletion and explain how to reconnect it.
Never switch storage locations or deletion modes automatically.

Verify each copy before removing its original. If space runs out, the
drive disconnects or verification fails, stop and preserve all unverified
originals. Report completed and outstanding files separately. Permanent
deletion is an explicit, configurable alternative with a clear warning
and confirmation.

In [Cleanup](../plugins/mobile-optimizer/commands/mobile-cleanup.md), inspect
potentially valuable files and exclude individual items before approving.
Use verified local trash by default, or archive the selection. Media needs
explicit approval. The existing permanent CLI group operation has no recovery
copy. Never substitute it if the trash volume is unavailable.
See [ADR 0006](adr/0006-recover-personal-files-during-cleanup.md).

## Retention and recovery

Show the space used by local trash and its [retention period](../GLOSSARY.md#trash-retention-period).
Default to 30 days. Offer 7, 15, 30, 60 or 90 days and a manual-only option.
Make the difference between free space on the phone and space used on
the selected trash volume clear before approval.

Offer [restore to phone](../GLOSSARY.md#restore-to-phone) at the original
location or recovery to a folder on the computer. The latter must work
without the phone attached if the trash volume is available. Preview the
destination and request approval before writing to the phone. Preserve
the recoverable copy on failure.
See the [local trash decision](adr/0005-recover-deleted-files-locally.md)
for the scope of the write exception.

## Requests with multiple operations

For “move the 2023 photos to the NAS and delete that year's screenshots”,
show a combined estimate and a separate plan for each operation. Count
overlapping files once, both in the item count and the space estimate.
If a screenshot is also in the photo selection, ask which action to apply
to the overlap only. Keep the unaffected choices intact. Resolve conflicts
before approval and approve destructive steps separately. A failure or
cancellation cannot authorize another action. Report outcomes per operation
and measure the phone's free space again.

## Worked transfer example

The owner asks to recover 20 GB without touching photos or videos from 2024
onward. The assistant proposes a video filter. The engine finds six matching
videos over 1 GB totaling 20.4 GB. Excluding 2023 as well leaves three videos
totaling 7.5 GB. The assistant explains the 12.5 GB shortfall and asks which
constraint, if any, the owner wants to revisit. It cannot broaden the
selection silently.

The owner can edit the selection, destination or operation. Recalculate the
preview after any edit and bind approval to the final selection and device.
Copy keeps originals and frees no space. Move removes each original only
after an identical copy is verified, including a renamed copy when
[recursive search](features/desktop-maintenance/transfer-performance.md) is enabled. Show the estimate before approval and measured free space after
the run. Keep unverified originals and explain any failures.

Today [offload](../plugins/mobile-optimizer/commands/mobile-offload.md)
filters photos and videos by folder, type, year and minimum size. The engine
uses a date in the filename or falls back to modification time. It checks
SHA-256 during execution. Equal sizes in a preview do not prove equality.
For individual selection, thumbnails, date ranges and filename filtering
use [the selected-file workflow](../plugins/mobile-optimizer/commands/mobile-files.md).
It builds a plan from the exact selection and rechecks it before acting.

## From a question to a verified result

The [assistant specification](features/intelligent-assistant/spec.md)
defines the shared behavior. Try “Show the five largest videos”, then
“Mostrami le ultime 5 foto” and “Ci sono dei PDF?”. Each successful
independent search replaces the last result set and clears its marks.
Undo restores the previous view and selection. Restoring a view never
restores authority to change files. A total-only question leaves the
view in place. If two sets differ, choose between them by count.

A new request can interrupt interpretation. Stopping the interpretation
discards pending filter and selection changes. Transfers retain their own
interruption and recovery controls. A partial scan identifies missing
sources when known. Review only the verified files or scan again.

In **Settings → Transfers**, set **Default folder organization** for personal transfers.
Open **Settings → Destinations** to select a different layout for a saved folder.
**Use default** restores inheritance. From a review, **Edit** affects only that transfer.

Under **Destination type**,
choose **Computer**, **Network drive** or **By name only** for a saved folder.
A request to copy to the NAS can use a network folder with any name. Quote a name to choose it
explicitly. If several folders match, choose one without losing your
selection or operation. Disconnected folders still count as matches.
Review the registered name and path. If the registration, mount or file
conflicts change, check the destination and review the plan again.

## Assistant access and usage

- Offer one action per provider to start setup. Show the provider's own sign-in
  or configuration step if required. Connecting alone should make no model
  request. Keep the existing selection when an assistant is unavailable.
- Use the provider's default model initially. Offer a model selector for the
  next request and show the actual model reported for each completed request.
  Never silently switch providers.
- Send only the request and relevant aggregate measurements by default.
  Keep the file inventory, media, thumbnails, paths and device identifiers
  local. Treat user-entered names as described above.
  Use constrained filters validated by the engine. A model response never
  grants authority to execute a file operation.
- Keep an optional details view with selection criteria, data shared, model
  and reported token counts. Distinguish request usage from session totals.
  Mark missing measurements as unavailable and label estimated costs.
- Prefer the owner's existing subscription where the provider supports
  that use. Offer a separately configured personal API key as an advanced
  option. Show the active billing method before the first request. If a
  plan limit is reached, pause AI requests and keep local controls available.
  Switching to a usage-billed API always requires an explicit choice.
- OpenAI documents an authorization flow for eligible ChatGPT plan usage
  in local open-source apps. Anthropic distinguishes signing into the
  unmodified Claude Code client from an embedded third-party assistant.
  The latter should use an API key or another supported integration. Do
  not import credentials from a client or assume a CLI login grants a
  third-party app access to the subscription.

See [ChatGPT plan usage](https://developers.openai.com/siwc/token-sharing-open-source/),
[Codex App Server](https://learn.chatgpt.com/docs/app-server),
[Claude Code integration terms](https://code.claude.com/docs/en/legal-and-compliance)
and [Claude usage reporting](https://code.claude.com/docs/en/agent-sdk/cost-tracking).

## Shared releases

Publish the plugin and supported desktop installers in one GitHub Release
under the same version and tag. Each remains separately installable.
macOS is the first desktop target. Include Windows and Linux installers
when those targets are supported. The [release workflow](releasing.md) stages both
archives and checks the common version before publication. Configure the
protected acceptance environment first. The arm64 app uses an ad hoc signature and manual updates. See [desktop architecture](adr/0004-share-the-engine-with-the-desktop-app.md).

## Manual updates

The settings panel calls GitHub only after an explicit check. The native bridge accepts a stable numbered release with an uploaded Mac ZIP and checksum file. It opens version-specific links under this repository. The owner chooses whether to download and install.
