# Mobile Optimizer desktop capability matrix

See [current coverage](#current-coverage) for the implemented workflows and remaining limits.

Baseline at `31ae672` on `docs/desktop-experience`. See the [approved specification](spec.md) for
the agreed design beyond this baseline. The [first desktop specification](../mobile-optimizer-desktop/spec.md#out-of-scope)
deferred general cleanup, app management, performance and health.
The separate `mobile-security` workflow and DNS controls remain outside this review.

The [host workflows](../../../plugins/mobile-optimizer/commands/), [command catalog](../../../plugins/mobile-optimizer/skills/mobile-optimizer/SKILL.md#the-tool)
and [CLI](../../../plugins/mobile-optimizer/scripts/mobopt/cli.py) define the plugin side.
Desktop coverage requires a reachable [workspace](../../../desktop/src/App.tsx)
or assistant interaction through the [native bridge](../../../desktop/src-tauri/src/lib.rs).
A nearby metric or an entry in Activity alone does not establish feature parity.

## Existing workflows

| Workflow | Available on desktop | Difference from the plugin |
| --- | --- | --- |
| [mobile-doctor](../../../plugins/mobile-optimizer/commands/mobile-doctor.md) | Guided ADB setup, connection states, device choice, saved profiles, local names and [Overview](../../../desktop/src/Overview.tsx) with model, Android version, charge and capacity. | The [report](../../../plugins/mobile-optimizer/scripts/mobopt/android/doctor.py) also includes manufacturer, API level, patch date and ADB version outside the structured phone details. |
| [mobile-storage](../../../plugins/mobile-optimizer/commands/mobile-storage.md) | [Storage](../../../desktop/src/Storage.tsx) shows capacity, measured files, types, folders, largest files, coverage and cached Android estimates. Refresh saves a dated result. The latest result opens offline. Overview offers screenshots and large videos for review. | The [bridge](../../../desktop/src-tauri/src/storage.rs) uses the default shared root and top 20. The CLI allows a different folder and result count. App and cache totals have no corresponding management view. |
| [mobile-files](../../../plugins/mobile-optimizer/commands/mobile-files.md) | [Files](../../../desktop/src/Files.tsx) supports browsing, filters, previews, selection, destinations, copy, move, resume, deletion, combined reviews and space goals. [Computer trash](../../../desktop/src/Trash.tsx) handles retention, expiry, emptying and recovery to a computer or the original phone. | The selected-file workflow covers individual files. It excludes technical locations from normal browsing and does not implement grouped cleanup. |
| [mobile-offload](../../../plugins/mobile-optimizer/commands/mobile-offload.md) | [Copy and Move](../../../desktop/src/Transfer.tsx) use [transfer](../../../plugins/mobile-optimizer/scripts/mobopt/android/transfer.py) on a selection. Ordinary media use year/month folders. The engine recognizes identical copies, protects collisions and verifies SHA-256 before removal. | [Offload](../../../plugins/mobile-optimizer/scripts/mobopt/android/offload.py) starts from DCIM, Pictures and Movies or explicit roots, filters by kind, cutoff year and minimum size, summarizes by year and writes a per-file TSV. Files has its own search scope, date criteria, review and progress. Matching results cannot be assumed. |

### Transfer performance at the baseline

Personal transfers search the destination tree for renamed copies during
execution. A capacity check can also trigger a search during review. The
desktop has no general switch or per-phase durations. See the [transfer
performance addendum](transfer-performance.md) for the shared Copy, Move
and Offload default and the distinction between search and verification.

## Gaps in the four requested workflows

| Plugin capability | Desktop today | Missing interaction or result |
| --- | --- | --- |
| [Cleanup](../../../plugins/mobile-optimizer/commands/mobile-cleanup.md) · plan | Storage estimates and suggestions. | Inspect counts, bytes, notes and media warnings for temporary files, thumbnails, gallery bins, installers, WhatsApp sent media, manufacturer rules, empty folders and app caches. |
| Cleanup · show | Individual file previews for browsable files. | Inspect one planned group, largest first, with more than the initial 50 entries on request. Empty folders free no file bytes. App caches have an estimate, no file list. |
| Cleanup · apply | Selected files go to verified local trash by default. Permanent deletion is an explicit choice. | Review whole groups, choose groups independently, require explicit media approval and show removed and remaining items. The current CLI removes files permanently and offers no individual exclusions. |
| [Apps](../../../plugins/mobile-optimizer/commands/mobile-apps.md) · inventory | [Android categories](../../../desktop/src/StorageCached.tsx) can show aggregate app, data and cache estimates. | Show installed apps by size, data, cache, last use and idle days. The host starts at 60 days. CLI default 0 shows all. Missing usage history cannot prove an app was never opened. |
| Apps · preinstalled | No package view. | Distinguish manufacturer suggestions with tested status and notes from the ten largest preinstalled data/cache consumers. The idle filter applies only to user-installed apps. |
| Apps · uninstall | No action. | Review one package, protection reasons and loss of data. Removing a preinstalled app for user 0 leaves its factory copy. Restoring access cannot recover lost data. |
| Apps · clear data | No action. | Explain the irreversible loss of accounts, settings and offline content inside one app. The app remains installed. This differs from trimming caches. |
| [Performance](../../../plugins/mobile-optimizer/commands/mobile-performance.md) · report | A [local slowness question](../../../desktop/src/AssistantInvestigation.tsx) measures RAM, overall CPU, battery temperature and storage. | Show swap, ranked memory and CPU processes (default five), load average and the three animation scales. Distinguish overall CPU from per-core percentages. Repeat a two-second sample before interpreting a spike. |
| Performance · actions | No controls. | Review one action at a time. Close cached background apps, trim app caches, change animation scales (0, 0.5 or 1.0) or recompile apps from usage profiles. Explain temporary effects and long-running work. |
| Performance · comparison | The owner can ask for another spot check. | The host guide calls for before/after reports, even with no improvement. The apply command alone does not produce the comparison. |
| [Health](../../../plugins/mobile-optimizer/commands/mobile-health.md) · device condition | Overview shows charge and storage. The slowness check adds temperature and low-space hints. | Show controller-reported battery condition, temperature, free space and days since restart with status and explanation. Charge and battery condition are different readings. |
| Health · other indicators | No health report. | The same read-only command also checks verified boot, bootloader, patch age, accessibility services, wireless debugging and apps installed outside recognized stores. Only patch date and age are included in the agreed Health scope. |

## Shared behavior and constraints

- **One workspace.** Preserve the [current layout](../../desktop.md#one-workspace-for-text-and-direct-actions)
  and [visual language](../mobile-optimizer-desktop/storage-ring.md#reading-order-and-layout).
  The goal field, active phone, IT/EN controls, light and dark surfaces,
  contextual review and visible progress already have established patterns.
- **One engine.** [ADR 0003](../../adr/0003-keep-desktop-operations-local.md)
  and [ADR 0004](../../adr/0004-share-the-engine-with-the-desktop-app.md)
  keep manual actions local. The [decoder](../../../desktop/src-tauri/src/engine.rs)
  requires a structured `data` object. The four reports currently return
  tables and notes. Their engine results need structured fields before
  native controls can display them reliably. Preserve existing CLI output.
- **One interpretation boundary.** The [assistant](../intelligent-assistant/spec.md)
  already supports local help, saved phrases, named destinations, conversations,
  budgets and optional providers. The [capability catalog](../../../plugins/mobile-optimizer/scripts/mobopt/assistant/capabilities.py)
  includes slowness and space goals. It lacks the four full workflows.
  Follow [structured requests](../structured-requests/spec.md) for validation.
  Only the engine resolves targets and measures outcomes. Only the owner
  approves changes. Keep app inventories, paths and device identities local.
- **One history per phone.** [Activity](../../../desktop/src/Activity.tsx)
  filters the journal by date and phone. [Normalization](../../../plugins/mobile-optimizer/scripts/mobopt/activity.py)
  omits executable undo commands. Some app, performance and offload entries
  lack a structured outcome and appear as unknown. Preserve operator session
  isolation and distinguish measured changes from estimated bytes.

## Integration cases

1. A sent photo is the only copy left. [Grouped cleanup](../../../plugins/mobile-optimizer/scripts/mobopt/android/cleanup.py)
   removes the entire group permanently. [ADR 0005](../../adr/0005-recover-deleted-files-locally.md)
   defaults selected files to verified local trash. The [cleanup decision](../../adr/0006-recover-personal-files-during-cleanup.md)
   extends that protection to personal files found in groups.
2. A cleanup plan and a space goal both include the same installer.
   [Cleanup and Performance](../../../plugins/mobile-optimizer/scripts/mobopt/android/disk.py)
   also share the same global cache operation. Count each opportunity once.
   A file's planned size and an Android cache estimate do not establish measured savings.
3. An [app](../../../plugins/mobile-optimizer/scripts/mobopt/android/apps.py)
   becomes the active keyboard after review. The engine must check protections
   again. Manufacturer suggestions alone cannot authorize an uninstall.
4. A [performance report](../../../plugins/mobile-optimizer/scripts/mobopt/android/performance.py)
   or [health report](../../../plugins/mobile-optimizer/scripts/mobopt/android/health.py)
   receives no temperature. Both currently substitute zero, while the
   [local investigation](../../../plugins/mobile-optimizer/scripts/mobopt/assistant/investigation.py)
   marks missing data unavailable. A missing reading must stay distinguishable
   from a measured zero in the shared result.

## Verification at the baseline

The targeted run passed 123 plugin tests covering changes, reports,
investigations, connection, storage history, suggestions and transfers.
Another 152 desktop tests passed across Overview, Storage, goals and transfer.
The [goals tests](../../../desktop/tests/goals.test.tsx) exercise the local
CLI with simulated Android input and mock IPC. The native routes were
inspected in source. No physical phone, live AI account or packaged app
was used for this comparison.

## Current coverage

The sections above describe the original gaps. [Ticket 30](issues/30-parity.md)
records the integrated checks. The links below lead to the corresponding
reviews and failure cases with synthetic phones.

| Workflow | Desktop entry point | What to compare |
| --- | --- | --- |
| Doctor and Storage | [Overview](../../../desktop/src/Overview.tsx) and [Storage](../../../desktop/src/Storage.tsx) | [Device details](issues/09-device-details.md), [folder, limit and coverage](issues/10-storage-scope.md) on the active phone and its saved report. |
| Files and Offload | [Guided archive](../../../desktop/src/GuidedArchive.tsx) and [transfer review](issues/05-compact-review.md) | [Yearly eligibility](issues/07-guided-archive.md), planned and verified paths, [optional duplicate search](issues/01-duplicate-search.md), [progress](issues/03-transfer-progress.md) and [Activity timings](issues/04-transfer-timings.md). |
| Cleanup | [Storage groups](../../../desktop/src/Cleanup.tsx) | [Technical cleanup](issues/12-technical-cleanup.md) and [individual exclusions and recovery](issues/13-recoverable-cleanup.md). The explicit permanent group command remains available in the CLI. |
| Apps | [Apps](../../../desktop/src/Apps.tsx) and [Activity](../../../desktop/src/Activity.tsx) | [Usage gaps](issues/14-app-inventory.md), protection at [removal](issues/15-app-removal.md) and [reset](issues/16-app-reset.md), then eligible [factory access restoration](issues/17-restore-app.md). Lost data stays lost. |
| Performance and Health | [Diagnostics](../../../desktop/src/Diagnostics.tsx) | [Health summary](issues/18-health.md), [process rankings](issues/19-performance.md), [optimization reviews](issues/21-background-and-compile.md) and [dated comparisons](issues/23-diagnostic-history.md). Security checks stay outside the desktop summary. |
| Typed and manual goals | [Analysis](../../../desktop/src/Analysis.tsx) and [space plan](../../../desktop/src/SpacePlan.tsx) | [Host candidates](issues/28-assistant-views.md), [multi-part requests](issues/29-assistant-plans.md), [overlapping estimates](issues/26-space-plan.md) and [interrupted steps](issues/27-plan-execution.md). A proposal grants no approval. |

Run `make check` and `make desktop-check` from the repository root.
After rebuilding the [macOS app](../../../desktop/package_macos.py), run
`python3 desktop/compare_engines.py`. The [comparison](../../../desktop/compare_engines.py)
checks the packaged Python and JSON files, then runs the standalone and
bundled CLIs with separate temporary homes and the same [simulated ADB](../../../plugins/mobile-optimizer/tests/fixtures/bridge/adb).
Keep [physical acceptance](issues/31-live-acceptance.md) separate.
