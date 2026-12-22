# Transfer performance and duplicate search

Approved as part of the [desktop specification](spec.md) and
[transfer review](transfer-review.md).

## Shared setting

Offer one persistent switch in **Settings → Transfers** for
[recursive duplicate search](../../../GLOSSARY.md#recursive-duplicate-search).
It starts **off** for Copy, Move and Offload, including copy-only Offload.
The local engine owns the setting across phones, folders, local drives
and mounted shares. Desktop, standalone CLI and both plugin hosts must
read the same choice. Allow CLI users to inspect and change it without
installing the desktop app. No per-transfer prompt or AI account is needed.

| Language | Label | Help |
| --- | --- | --- |
| IT | Cerca duplicati in tutta la destinazione | Trova anche i file rinominati. La ricerca può rallentare i trasferimenti, soprattutto su NAS. |
| EN | Search the entire destination for duplicates | Finds renamed files too. Searching can slow down transfers, especially on a NAS. |

The engine must apply the same policy for a manual or assistant request.
It owns the checks and the effective setting in the reviewed plan. The
assistant cannot enable a search or bypass verification. When the setting
changes, new plans use the new choice. An existing review or interrupted
job cannot silently change behavior.

| Case | Search off | Search on |
| --- | --- | --- |
| Planned path is free, same bytes exist elsewhere | Copy to the planned path. An additional copy is possible. | Allow reuse of a verified match under another name. Report its actual location. |
| Planned path already contains identical bytes | Verify and reuse it. | Verify and reuse it. |
| Planned path contains different bytes | Report a conflict and never overwrite. | Same protection, even with a match elsewhere. |
| Insufficient space | Account for verified copies at exact targets only. If still short, report the gap without a recursive fallback. | Only verified matches may reduce the required bytes. |

With search off, never walk the destination tree during planning, space
checks, execution or resume. Limit filesystem checks to the chosen volume,
required parent directories, exact targets and reviewed recovery records.
Do not collapse different requested target paths just because two files
in the batch have identical content. Continue checking conflicts within
the batch. Offload must also skip the media scan during planning and
omit the same-size hint when no search was run. Operator sessions never
search or reuse other customers’ files, regardless of the global setting.

Always verify source identity, destination identity and SHA-256 for new
or reused copies. Preserve overwrite protection and interrupted transfer
recovery. Copy and copy-only Offload keep originals. Move and Offload
with removal must recheck the original and the verified copy before
removing each original. Failure or uncertainty must preserve the original.
The earlier [renamed-file expectation](../mobile-optimizer-desktop/issues/12-verified-copy.md)
applies only when recursive search is enabled.

## Progress and timings

Show one current phase beside a familiar icon, one slim progress bar and
the completed file count. Announce the phase before starting a slow step,
including checks during preview. Use an indeterminate indicator while the
amount of work is unknown. Once a file count is available, count completed
items only. Keep the existing stop action accessible. Never display a
percentage inferred from elapsed time.

| Moment | Italian | English |
| --- | --- | --- |
| Check the destination | Controllo destinazione | Checking destination |
| Search only when actually running | Ricerca duplicati | Searching for duplicates |
| Transfer new bytes | Copia in corso | Copying |
| Verify a new or existing copy | Verifica della copia | Verifying copy |
| Remove a verified original when approved | Rimozione originale | Removing original |

Skip phases that do not run. Reusing an identical target must not look
like a new copy. Show the result after completion, with actual paths and
any retained originals available for review. Keep phase events separate
from completed-file events so reporting progress cannot advance a job.

In Activity, show total active time for the transfer. Expand its details
to see short horizontal bars and elapsed values on a common scale. Group
timings once per transfer, including pauses, failures and resumed attempts
without double-counting completed work. Exclude time waiting for approval
and time paused. Keep preview time separate from confirmed execution.
Record local durations without adding names, paths or identifiers to
timing data. Expose the same measurements in structured plugin results.
Older records with no measurements have unavailable timings.

Measure destination checks, optional search, data transfer, synchronization,
verification, final publication and removal where applicable. The current
[ADB pull](../../../plugins/mobile-optimizer/scripts/mobopt/android/adb.py)
writes directly into a temporary file on the destination. Report that
interval once as transfer including destination write. Show separate
network write time only if measured independently.

## Deferred work

Defer a persistent archive index. Avoid storing an additional file
inventory or maintaining stale entries after external changes. Revisit
only if measurements with search enabled justify it.

## Evidence at `31ae672`

- [Transfer execution](../../../plugins/mobile-optimizer/scripts/mobopt/transfer.py)
  builds an index before processing the first pending file. The
  [Android transfer code](../../../plugins/mobile-optimizer/scripts/mobopt/android/transfer.py)
  walks eligible directories and reads file metadata before filtering
  candidates by size. Digests verify candidates. The exact target check
  is separate. The first per-file progress event follows processing.
- The [capacity check](../../../plugins/mobile-optimizer/scripts/mobopt/destinations.py)
  can also index the destination when free space is below the sum of ready
  file sizes. The [standalone offload workflow](../../../plugins/mobile-optimizer/scripts/mobopt/android/offload.py)
  has a separate media search in planning and confirmed execution.
- A simulated personal copy of one small PDF into a local tree of 100
  unrelated files enumerated all 100 before the first pull. Repeating
  the copy enumerated 101 before reusing the exact target without a pull.
  This establishes operation order. It does not measure network latency.
- [Activity](../../../desktop/src/Activity.tsx) reads the [local journal](../../../plugins/mobile-optimizer/scripts/mobopt/runlog.py).
  The plan timestamp and the last journal entry bracket owner approval
  and execution. They cannot isolate the time spent searching, transferring
  or verifying. Avoid copying personal filenames or identifiers into reports.

## Acceptance checks

Use a simulated phone and count directory walks independently of elapsed
time. Compare an empty target with a deep tree of unrelated files. With
search off, require zero recursive walks in both, including low space and
resume. Exercise both settings with existing, renamed, same-size but
different, changed and missing files. Verify contents, outcomes and
originals. Include different paths for identical files in one selection.

Keep the [existing renamed and low-space cases](../../../plugins/mobile-optimizer/tests/test_transfer.py)
under explicit search-on coverage. Add matching search-off cases. Measure
an authorized mounted share separately before claiming an end-to-end gain.

Verify the shared setting across restarts and interfaces. Cover Copy,
Move and both Offload modes, including [Offload planning and execution](../../../plugins/mobile-optimizer/tests/test_changes.py).
Keep [operator isolation](../../../plugins/mobile-optimizer/tests/test_operator.py)
in both modes. A failed verification must prevent removal.

For a single slow file, observe the first phase before completion. With
search disabled, no search phase or search duration appears. With search
enabled, a real scan is visible before the first copy. Check that delays
on the confirmation screen do not inflate execution time, a resumed
operation does not repeat completed-file counts and the timing bars
remain readable in both languages and themes.
