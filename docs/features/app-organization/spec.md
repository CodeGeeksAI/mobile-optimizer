# Organize apps by purpose

**Status:** ready-for-agent

[Desktop design](../../desktop.md#organize-apps-planned) · [Glossary](../../../GLOSSARY.md#app-drawer) · [Classification privacy](../../adr/0007-keep-app-classification-local-by-default.md) · [Launcher recovery](../../adr/0008-require-recoverable-launcher-changes.md)

## Problem statement

Finding a travel app among several pages of icons takes time. Reorganizing
them one by one also risks losing familiar folders. The existing Apps view
lists installed packages and the latest recorded use. Neither tells an
owner which icons appear in the app drawer or where to move them.

## Solution

Open **Apps → Organize apps** (**Applicazioni → Organizza applicazioni**)
or ask “Organizza le mie app per funzionalità”. Start with one editable
proposal for the app drawer. Keep Home separate, even when the launcher
offers only Home. Explain the missing drawer and ask before switching.

For example, the owner sees fictional Railbird and City Compass under
Travel, Pocket Ledger outside folders and an unfamiliar icon under
**To classify**. “Move City Compass to Outdoors and remember that”
updates the draft and saves one preference for this phone. If the launcher
cannot reproduce groups, the owner still gets the plan and an explanation
of the closest manual steps. No change has been applied.

## User stories

1. As an owner, I want to start in Apps or chat so that both show the same plan.
2. As an owner, I want to organize the app drawer independently so that my Home stays familiar.
3. As an owner, I want a list of eligible personal icons so that private or work apps stay out.
4. As an owner, I want to see gaps in coverage so that I can tell what the organizer could verify.
5. As an owner, I want a local grouping by function so that I can work without an AI account.
6. As an owner, I want to choose a template or custom groups so that my categories fit my routine.
7. As an owner, I want to combine context, frequency, minimalism and color so that I can find apps my way.
8. As an owner, I want to classify unknown apps myself so that guesses do not determine their placement.
9. As an owner, I want to inspect the exact data and provider before sharing names so that I control disclosure.
10. As an owner, I want to decline an AI request or recover from a timeout so that I can continue locally.
11. As an owner, I want to preserve existing folders by default or start fresh so that I control the scope of change.
12. As an owner, I want to lock apps and folders so that later proposals respect familiar positions.
13. As an owner, I want to edit pages, folders and icons visually and in chat so that I can correct a draft quickly.
14. As an owner, I want to request alternatives and compare them so that I can choose a layout before applying it.
15. As an owner, I want to save or forget a preference for one phone so that I decide which corrections persist.
16. As an owner, I want suggestions for new apps on reconnect so that I can maintain my arrangement incrementally.
17. As an owner, I want to see what my launcher supports so that I can distinguish a proposal from an executable change.
18. As an owner, I want guidance for manual placement so that I can use a plan on an unsupported launcher.
19. As an owner, I want to control screen capture separately from image sharing so that I can decline either.
20. As an owner, I want a review of every move and folder change so that I can approve the whole plan once.
21. As an owner, I want a recoverable copy of the original layout so that I can undo a verified change.
22. As an owner, I want execution to stop on interference so that gestures never continue into another screen.
23. As an owner, I want to distinguish completed, pending and uncertain steps so that I can decide how to recover.
24. As an owner, I want to keep, resume or restore an interrupted arrangement so that a disconnect does not force a restart.
25. As an owner, I want to name, favorite and delete local layouts so that I retain the arrangements I need.
26. As an owner, I want a verified result in Activity so that I know which changes actually reached the phone.

## Implementation decisions

### Inventory and scope

The shared engine distinguishes installed packages, launchable entries
and icons observed in a launcher view. Preserve separate identities for
different entries with the same label. Scope identity to the active phone,
personal profile and launchable component. A package name or a label alone
cannot identify a position. Exclude hidden and protected apps, private
spaces and work profiles. A missing label is different from an invisible app.

Use only confirmed visible entries for organization. When reliable visibility
is missing, offer local manual selection of icons the owner confirms seeing.
Keep unverified entries out of automatic moves. Never infer that a missing
icon has been uninstalled. Report incomplete coverage without revealing
excluded names. Keep the existing Apps inventory and removal protections intact.

### Plans and preferences

A plan has one phone, view, set of eligible entries, groups, placements,
locks and unresolved entries. Distinguish an observed layout, a saved
organization and a recovery snapshot throughout the UI. A proposed group
can map to a category, a folder or just guidance. If grid dimensions are
unknown, show groups and omit precise positions and page counts.

Start with dynamic groups or an editable template. Avoid singletons,
combine small groups and split large ones when useful. Preserve observed
folders by default. A fresh arrangement still respects locks. Show conflicts
instead of silently moving a locked item. Leave frequent apps outside
folders on request. Require actual frequency evidence for frequency ranking
and icon data for color. Explain unavailable strategies. Show uncertain
matches under **To classify** (**Da classificare**).

Keep one draft across drag, keyboard and chat edits. Generate one proposal
initially. Generate additional versions only on request and compare strategy,
folders, pages when known and ungrouped apps. Preserve manual corrections.
Only an explicit request saves a preference. Save a per-phone inventory
baseline with the chosen organization. On reconnect, use the next authorized
inventory refresh to propose placements for additions without changing
the phone or starting a remote request.

### Assistant boundary

Classify locally first. Before a remote classification, show the provider
and proposed names, allow exclusions and require explicit consent. Keep
package IDs, usage, device identifiers, layout records and raw UI data
local. Use request-scoped references to map replies. Reject unknown or
duplicate references, attempted commands and edits outside the draft.
A declined request, invalid answer or unavailable provider leaves a usable
local plan. An assistant can propose changes but cannot execute ADB,
approve the plan or initiate recovery.

### Launcher support

Track capabilities per launcher, version and view. Distinguish recognition,
layout reading, manual guidance, automatic changes and restoration. Show
unknown capabilities as unverified. Read structured state first. If it is
insufficient, request permission to capture just the selected view and
process it locally. Discard temporary screenshots and raw interface data
after analysis. Sharing a reviewed image needs separate consent. Skip
capture or sharing when unrelated content cannot be excluded.

Start the Samsung One UI Home app drawer feasibility study during phase 1.
Record whether icon identity, folders, pages, grid, ordering mode and
interruption can be observed reliably. Prefer supported interfaces. The
[current input restriction](../../../CLAUDE.md#safety-invariants) remains
in force. A gesture experiment requires a separate explicit review of the
exception, corresponding tests and a PR title disclosing the change.
Feasibility work can conclude that automation is unavailable. This outcome
must leave the editor and manual guidance usable.

### Approval and recovery

Before applying, capture the original arrangement locally and prove that
restore is supported for this configuration. Show exact moves, folder
creation and renaming, unresolved entries and snapshot status. Use a
single-use approval for the exact plan and starting state. Recheck the
phone, profile, launcher and version, target view and layout. Any change
invalidates approval. Keep dry run as the default. Neither chat nor a
previously saved plan can confirm a change.

The local engine records the attempt before the first move and verifies
each expected result before continuing. Stop on disconnect, call, user
interaction, unexpected screen or inconclusive evidence. Reconcile against
the same phone after interruption. Distinguish completed, pending and
uncertain work. Offer to keep the current layout, or preview a safe resume
or restore with fresh confirmation. Never replay an uncertain step blindly.
Record actual outcomes and recovery availability in Activity.

Retain the latest ten layouts per phone plus favorites and any snapshots
required for unresolved recovery. Allow naming, favoriting and deletion.
Protect recovery records against deletion and rotation. Restore only a
compatible snapshot after reviewing any drift. Keep raw captures out of
history, logs and fixtures.

## Testing decisions

Verify observable behavior at three levels. An accepted command alone
cannot prove an icon moved.

1. **Shared engine with a simulated phone.** Exercise public reports and
   confirmed workflows with invented data. Follow the existing app review
   and animation recovery tests. Check resulting state, calls that must
   never occur, journal outcomes and the outbound payload to a fake provider.
2. **Plugin and desktop parity.** Replay the same cases through plugin
   workflows and the desktop bridge and editor. Compare proposals, errors,
   approval scope and recovery options. Check Italian and English, both
   themes, keyboard use and the compact desktop layout.
3. **Physical acceptance.** On explicitly authorized test hardware record
   launcher and Android versions, view, ordering mode and observed outcomes.
   Verify positions before and after, interruption, restoration and the
   untouched other view. Separate pass, failure and unavailable evidence.
   A simulated pass cannot enable automatic support.

### Acceptance scenarios

| Given | When | Expected result |
| --- | --- | --- |
| Two icons share a label and a third belongs to a private space | The owner groups apps | Distinct visible entries survive and the private entry never enters the plan or payload. |
| Only last use is known | The owner requests frequency ordering | The limitation is visible and local grouping remains available. |
| A locked folder conflicts with a suggested change | A new alternative arrives | The lock holds and the conflict is visible. |
| The owner declines a name or image disclosure | The assistant would contact a provider | No declined content leaves the computer and the draft survives. |
| No reliable drawer layout is available | The owner opens the editor | Grouping remains available without fabricated positions, a Home switch or an Apply action. |
| A different phone or layout appears after review | The owner confirms | Zero moves occur and a new preview is required. |
| A call interrupts a move | The owner returns | The engine reconciles before offering recovery and leaves uncertain steps untouched. |
| The eleventh layout is saved | Older records include a favorite and an interrupted operation | Both protected records survive rotation, isolated to their phone. |

## Out of scope

Installing a replacement launcher or phone companion, unlocking the device,
root access, modifying private launcher databases, reorganizing widgets,
uninstalling apps, changing work or private profiles and blanket support
claims for an entire phone brand are outside this feature.

## Further notes

Follow the [four delivery phases](../../desktop.md#delivery-order).
Classification and editing can ship independently of physical automation.
A missing safe restore path keeps the affected configuration guidance-only.

## Implementation tickets

Start with 01 and 02 independently. The table lists direct prerequisites.
A ready-for-agent ticket can start once its prerequisites are done. Live
actions also require the authorization and physical evidence described
in the ticket. Model and thinking recommendations apply to the coding
agent working on each ticket. They leave the in-app assistant unchanged.

### Delivery rules

Follow the [repository contract](../../../CLAUDE.md) and [shared engine decision](../../adr/0004-share-the-engine-with-the-desktop-app.md).
Deliver each user-facing change through the shared engine, plugin workflow
and corresponding desktop controls. Keep the plugin usable independently.
Use structured reports, named bridge operations and the same checks from
either interface. Update the bilingual guides and regenerate derived skills
when sources change. Run the repository checks and record actual evidence
against the [three test levels](#testing-decisions) for the affected behavior.

### Ticket index

| Ticket | What it delivers | Blocked by | Recommended model | Thinking |
| --- | --- | --- | --- | --- |
| [01 Find eligible personal app icons](issues/01-eligible-icons.md) | Open Organize apps and see which personal icons can be grouped, with a clear explanation of incomplete coverage. | None | `gpt-6.3-astra` | `high` |
| [02 Assess Samsung One UI Home safely](issues/02-one-ui-study.md) | Give maintainers an evidence-based decision about which drawer operations are worth testing on Samsung One UI Home. | None | `gpt-6.3-astra` | `xhigh` |
| [03 Group apps locally by purpose](issues/03-local-groups.md) | Ask for functional organization without an AI account and get one editable grouping shared by the plugin and desktop. | 01 | `gpt-6.3-astra` | `high` |
| [04 Classify selected names with consent](issues/04-name-consent.md) | Let the owner ask the assistant for better categories after reviewing precisely which app names would leave the computer. | 03 | `gpt-6.3-astra` | `xhigh` |
| [05 Edit pages, folders and locked placements](issues/05-visual-editor.md) | Rearrange a draft visually or with the keyboard while keeping selected icons and folders in place. | 03 | `gpt-6.3-astra` | `high` |
| [06 Compare organization strategies](issues/06-alternatives.md) | Compare a chosen strategy with an alternative while preserving the original draft and its locks. | 05 | `gpt-6.2-sol` | `high` |
| [07 Refine the visible plan through chat](issues/07-chat-edits.md) | Refine an existing proposal in natural language without losing manual edits, locks or control of disclosure. | 04, 05 | `gpt-6.3-astra` | `high` |
| [08 Suggest placements for newly seen apps](issues/08-saved-organization.md) | Save a chosen organization and suggest additions for that phone after reconnecting. | 05 | `gpt-6.3-astra` | `high` |
| [09 Show available launcher features](issues/09-launcher-capabilities.md) | See the capabilities of the current launcher and version for the drawer and Home independently. | 01 | `gpt-6.2-sol` | `medium` |
| [10 Read the arrangement and guide manual changes](issues/10-layout-guidance.md) | Compare observed folders with a proposal and follow manual placement instructions appropriate to the active launcher. | 05, 09 | `gpt-6.3-astra` | `xhigh` |
| [11 Inspect an authorized launcher image](issues/11-visual-fallback.md) | Offer temporary local visual analysis when structured layout reading leaves gaps. | 10 | `gpt-6.3-astra` | `xhigh` |
| [12 Manage recoverable layout history](issues/12-layout-history.md) | Browse local snapshots and see whether an earlier arrangement could be restored on the selected phone. | 10 | `gpt-6.3-astra` | `high` |
| [13 Review one exact arrangement](issues/13-plan-review.md) | Inspect a complete change list and the recovery status before issuing one single-use approval in a simulated supported configuration. | 12 | `gpt-6.3-astra` | `xhigh` |
| [14 Verify each simulated launcher change](issues/14-verified-moves.md) | Demonstrate controlled application to a simulated launcher with progress and a trustworthy Activity result. | 02, 13 | `gpt-6.3-astra` | `xhigh` |
| [15 Recover an interrupted simulation](issues/15-resume-restore.md) | Recover safely from a simulated partial change by keeping the layout, resuming or restoring an original snapshot. | 14 | `gpt-6.3-astra` | `xhigh` |
| [16 Verify and gate One UI automation](issues/16-one-ui-acceptance.md) | Establish whether one exact One UI configuration supports reversible automatic changes and expose only capabilities proved on hardware. | 15 | `gpt-6.3-astra` | `xhigh` |
