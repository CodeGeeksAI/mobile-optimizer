# 31. Verify the packaged app, Android and NAS

**Status:** blocked

[Specification](../spec.md) · [Requirements](../spec.md#acceptance-scenarios) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

A release reviewer can distinguish verified behavior on a real Mac and phone from simulated results and unmet prerequisites.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Interpreting physical evidence across USB, network storage and two hosts requires careful control of scope and timing.

## Acceptance criteria

- [ ] Use a matching packaged Mac app, installed Codex and Claude Code hosts, authorized Android hardware and a mounted test share. Record versions and redacted pass, fail or blocked evidence. Use only explicitly authorized disposable test data and actions.
- [ ] Compare small copies to a deep archive and a small folder with search off and on. Record preview, first visible phase, active times and outcomes separately from user wait. Verify hashes, collisions, retained originals, move and safe resume.
- [x] Check phone analysis, relevant warnings, plan exclusions, scoped recovery, diagnostic history and Activity. Demonstrate both languages and themes. Record unavailable or unauthorized app changes and device checks as unverified.
- [x] Confirm operator isolation across customers and restarts. Keep simulated substitutions separate from physical evidence. Do not publish, make unapproved changes or claim readiness from automated checks alone.

## Blocked by

- [30 Verify end-to-end parity and visual usability](30-parity.md)

## Verification · 2026-12-22

**Partial verification.** The packaged CLI and desktop window ran on
real hardware. File changes used an approved test source and isolated
destinations. No prompts were sent to model providers. The candidate
was not published. Live host prompts, mid-file interruption and a
two-phone handover still lack evidence.

### Workstation

| Check | Result |
| --- | --- |
| macOS | 27.3 (26C62) |
| Codex CLI | 0.179.0. Version returned with a sandbox warning about PATH aliases. |
| Claude Code | 2.1.335 |
| Android Debug Bridge | 1.0.41, platform tools 37.0.3-16887417 |

Only version checks ran in the installed hosts. Host prompts and paid
services were outside the approved scope. The transfer trials used the
packaged engine before the final assistant-only rebuild. A subsequent
SHA-256 check matched the restored phone source and all six NAS copies
in the isolated test folder. **Restoration changed the Android file
modification time.**

### Physical checks

| Scope | Evidence |
| --- | --- |
| Matching Mac app, Android and mounted share | Ad hoc macOS build 0.4.0, packaged engine on one authorized Android 16 phone (API 36) over USB and a mounted NAS. No release signing. |
| Collision | Passed. A conflicting marker created after preview survived alongside the original. |
| Resume | Passed. Stopping before file one left it pending with no published target. A dry run and approved resume produced a matching SHA-256. Mid-file interruption remains unverified. |
| Move and scoped recovery | Passed. A reviewed restore from managed trash returned the original bytes and refused to overwrite the occupied path. A separately reviewed move verified a copy in a new NAS directory before removing the source. A fresh review of the retained trash record then restored the original path and SHA-256 again. |
| Phone analysis | Passed offline in 11.0 s. All five reports returned, including complete storage and cleanup results. Two priorities appeared. No attention warnings arose, leaving their display unverified. |
| Exclusions | The initial 10 GB plan with Keep photos selected no steps or photos and showed the full 10 GB shortfall. All protected candidates observed on the first pages of files and apps were blocked. Later pages and edits remain unverified. |
| History and Activity | One dated diagnostic reading. Activity recorded five completed copies, one trash operation, one move and two restores. A comparison over time remains unverified. |
| App changes and device settings | Unverified. No live uninstall, reset, app recovery, cache, background, compilation or animation changes were tested. |
| Packaged connection | Passed twice after the rebuild. Separate temporary profiles requested Italian/light and English/dark. In both, the WebView reached the real phone through the native bridge and engine, confirmed by the saved profile. |
| Packaged interactions | A subsequent native UI check with the connected device and isolated test profile confirmed English in light mode. Settings showed recursive duplicate search off. Opening Overview displayed live storage, battery and memory readings. The previous scroll position carried over from Settings, leaving the analysis button above the visible area. The native interaction pass below covers all four language and theme combinations and visible transfer progress. |

### Operator isolation

**Passed in the packaged CLI** with an isolated profile, one real phone
and two synthetic customers. A created a conversation and performance
reading. A fresh process ran startup without first ending A, simulating a
crash. Startup returned idle and the engine refused A’s stale token.
B received a different token, empty history, no journal entries and no
conversations. B could neither reopen A’s conversation nor reuse a personal
file selection. Ending B and restarting returned idle. A two-phone handover
remains unverified. The native interaction pass below covers an interactive
restart.

### Copy measurements on the mounted NAS

The packaged CLI copied 2,251,253 bytes per trial into fresh directories.
The small folder started empty. The deep tree contained 24 unrelated
synthetic files at each of eight levels, 192 files in total. In all four
runs the new target and retained original matched the source SHA-256.

All durations are in milliseconds. “First” is time to the first destination
check event from the CLI, measured separately from each invocation's start.
For the first visible phase in the packaged UI see the native trials below.
Wall time includes process overhead. Active time sums the final measured
phases once, with search included in execution. Scripted confirmation
excluded user wait. No search event or duration appeared with search off.

| Folder | Search | Preview wall | Preview first | Preview active | Run wall | Run first | Run active | Search time |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | Off | 555 | 319 | 224.775 | 1,335 | 329 | 987.841 | — |
| Deep | Off | 563 | 368 | 178.973 | 1,602 | 439 | 1,147.436 | — |
| Small | On | 593 | 376 | 204.076 | 1,247 | 379 | 852.476 | 1.454 |
| Deep | On | 564 | 331 | 218.737 | 2,571 | 337 | 2,218.507 | 1,214.025 |

These are single observations of the [transfer checks](../transfer-performance.md#acceptance-checks).
They do not establish a general speed improvement.

### Simulated checks

The final [engine comparison](../../../../desktop/compare_engines.py) verified
the bundled Python scripts and JSON resources against the checkout and
compared the standalone and packaged workflows using simulated ADB.
[Ticket 30](30-parity.md#verification) covers simulated IPC in headless
Chrome, including English and Italian in light and dark themes.

126 focused Python tests passed for restore, transfer, operator sessions,
diagnostic history, phone analysis and recoverable cleanup. In a separate
one-off check using the [restore fixture](../../../../plugins/mobile-optimizer/tests/test_restore.py),
the first restore blocked a second write to the occupied path. After moving
the simulated file aside, a new review of the same retained record restored
identical bytes. The recovery copy remained intact and replaying the
consumed review failed. No hardware participated in these checks.

### Native interaction pass · 2026-12-22

An ad hoc build on the same Mac, Android device and mounted test share
ran in a separate test profile. The following observations came from
the native window, with the assistant disconnected.

- Stopped analysis from Diagnostics at 3/5. Overview retained three
  completed checks. Repeating the analysis returned five results and
  two recommendations. Changing language and theme during that run
  preserved progress. The empty-folder recommendation opened the
  matching cleanup group.
- Changing the storage scope to app media started a new measurement
  and collapsed device totals. Parent traversal was blocked. A missing
  folder showed unavailable values. A custom root still allowed a
  return to the application list during a scan.
- Filtered 512 applications by recorded use, package and installation
  type. Negative days were rejected and an unmatched search returned
  an empty state. A protected system app offered no removal action.
- Reviewed and cancelled the four performance actions. Measured with a
  limit of 100 processes, switched to History and checked two periods.
  Activity displayed the two earlier unconfirmed compilation attempts.
  A restore preview refused the occupied path.
- An exact filename matched two items. Selecting only the authorized
  path survived grid and list switches. Leaving Files invalidated the
  open copy review. The annual view for the approved folder showed
  26 files, then 25 after excluding the newest year. Changing the
  cutoff immediately invalidated the old totals. No move was applied.
- The space planner rejected zero and accepted a decimal comma. With
  photo protection on, the initial selection stayed empty across pages
  one and two. Filtering to cleanup reset pagination. The plan was discarded.
- In operator mode the first session had no personal Activity, trash or
  diagnostic records. A local PDF query returned 20 unselected results.
  The second session started without that query or selection. Cancelling
  its file scan showed partial coverage and allowed a fresh scan.

Both reviewed copies used the same approved 2,251,253-byte file. With
recursive search off, the first run created one verified NAS copy. With
search on, the second recognized the existing copy and wrote zero new
bytes. Independent SHA-256 checks matched the phone and NAS. The original
preference was restored.

| Native trial | Preview phases | Execution phases | Search only | First observed progress |
| --- | ---: | ---: | ---: | ---: |
| New file, search off | 121 ms | 1,025 ms | skipped | 496 ms |
| Same file, search on | 393 ms | 1,320 ms | 847 ms | 498 ms |

Phase sums come from the journal and exclude confirmation time. First
progress is an upper bound measured from the UI click through the first
accessibility observation. These were different workloads on one share.
The runs do not establish a general speed ratio.

### Retest after UI fixes

The rebuilt and locally signed bundle started idle after exiting with a
customer session open. Returning to the original test profile restored
the two copy records. The duplicate search phase in Activity matched
the journal at 847 ms. System language, appearance and automatic file
layout were restored. The application was left on Overview.

| Reproduction | Expected behavior confirmed in the native window |
| --- | --- |
| Review the same animation duration as all three current settings | The review explains the duration is already active. Only Back is offered. |
| Enter 101 processes in Italian, then 5 | The localized range message appears and measurement stays disabled until the input is valid. |
| Start a measurement and immediately switch to History | All four performance actions are disabled while measuring. History receives the new sample without a manual refresh. The local timestamp matches Performance to the second. |
| Filter by the name of two equally sized files in different folders | List and grid expose two distinct folder labels, including on the checkboxes. No marks remain after clearing the selection. |
| Open Privacy, Conversations and assistant setup by mouse, then press Escape | Each panel closes in WebKit. The trigger regains focus. |
| Change language and theme | English and Italian are readable in light and dark mode. The reading is unchanged when switching language. |

The full release gate remains open. This pass did not confirm any
destructive maintenance action, change device settings, activate a
paid provider or send user data to a model.
