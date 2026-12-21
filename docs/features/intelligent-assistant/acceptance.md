# Assistant hardware acceptance

2026-12-21 · [Ticket 24](issues/24-acceptance.md) · Development checkout

## Scope

**Passed within the tested scope.** Two approved moves delivered eight
photos to distinct NAS folders with one confirmation each. Both attempts
that failed verification or publication preserved the originals.

The test used an authorized Mac running macOS 27.3, Android 15 over ADB
and a mounted SMB share. A and B are separate customer sessions on **one
phone**. A contains five JPEGs, five copies of a synthetic video and a
two-page PDF. B contains three other JPEGs. A temporary wrapper restricts the ADB
inventory and MediaStore query to the active test directory. A complete
scan here covers only that directory. The sets exercise category changes
and counts. With exactly five photos and five identical videos in A,
they cannot distinguish competing top-five rankings.

The Italian React UI runs under Vite in headless Chrome at 1240 × 780.
A test bridge calls the plugin CLI for proposals, scans, previews, selection,
planning, transfer and session end. It substitutes native startup, history
lookup and connection status for the model provider. A fresh browser opens
for each customer. The bridge rejects online requests, the CLI receives no
provider or billing option and page requests are restricted to loopback.
Calls and tokens refer to the model route, with no account or billing query.

## Offline sequence and archive results

Each timing pair gives milliseconds from submission to the first nonempty
progress message and to the visible result or review. The DOM observer
started just before Enter. These are individual runs. The click
count excludes typing, submission, setup and ending a session.

| Request | First run (ms) | Final run (ms) | Clicks | Final result |
| --- | ---: | ---: | ---: | --- |
| A · mostrami i 5 video più grandi | 7 / 2145 | 7 / 2245 | 0 | Five videos |
| A · mostrami le ultime 5 foto | 5 / 3120 | 3 / 339 | 0 | Five photos |
| A · ci sono dei pdf? | 4 / 384 | 5 / 352 | 0 | One PDF, no other rows |
| A · pezzi grossi | 3 / 2471 | 3 / 1851 | 0 | Saved rule returned five videos |
| A · spostami tutte le foto sulla nas | 5 / 4439 | 4 / 5161 | 1 | Five photos, 4,537 B |
| B · spostami tutte le foto sulla nas | — | 6 / 4842 | 1 | Three photos, 2,723 B |

Both sequences used **zero provider calls and zero model tokens**. A had
five ready preview responses on each run. Each move had one review, no
execution before approval and one dedicated confirmation. The successful
runs took a further 5,422 ms for A and 3,767 ms for B from click to result.
An independent check confirmed the exact file inventories, relative paths
and SHA-256 digests in both customer folders.

After each session ended the app returned to idle, the customer work
directory was gone and no files, previews or previous answers remained
on screen. B opened with a clean view. This verifies visible handover
and workspace removal. Native history lookup and reuse of the same
browser process remain outside this run.

## Failures found before the successful runs

**First move failed.** The SMB share rejected both hard linking and
`renamex_np(RENAME_EXCL)` with `ENOTSUP` (45). A separate probe on the same
share reproduced both errors. The job paused with the first file unavailable
and retained, four pending and zero complete. The new archive contained
directories but no files. All five originals still matched their preflight
SHA-256 digests on the phone.

**Resume retained all five originals.** With exclusive destination creation
as a fallback, the UI resume reported five unverified files. Independent
hashes matched for all five copies and their sources. A separate probe
showed that the SMB modification time changed during the first read after
`utime` and then stabilized. The engine now repeats the full digest check
once when only that timestamp changes. A newly approved plan passed.
The five earlier test copies remain separate on the NAS and are excluded
from the successful totals.

## Recovery checks on the real CLI

- **Destination substitution passed.** Replacing the empty test directory
  before a dry run caused an explicit request to reconnect the original
  folder. The PDF stayed intact.
- **Collision passed.** After restoring the folder, a conflicting file
  blocked the approved move. Both the conflict and the phone PDF retained
  their original bytes. A new review and approval after clearing the test
  conflict delivered the PDF and removed its source.
- **Stop and resume passed.** A cooperative stop after one completed video
  left four verified originals. Following review and renewed approval, all
  five source digests matched the archived video. Deduplication left one
  MP4 and the PDF in the separate recovery folder. The final check found
  all 14 original paths absent, the operator idle and zero workspaces.

## Repeating the checks safely

1. Obtain permission for the specific test devices, destination and actions.
   Use only disposable data, a fresh private optimizer home and a new empty
   directory on a verified mount. Keep a local manifest of source paths,
   sizes and SHA-256 digests. Check the phone binding and exact scan against
   it. Stop on any unexpected file, identity change or gap. Never submit an
   unrestricted all-photos move on a mixed-use device.
2. Start an operator session offline. Register one professional destination
   named `NAS`. Review and save “pezzi grossi” as a professional shortcut
   for “mostrami i 5 video più grandi”. Replay the A rows in order. Count
   clicks after Enter through confirmation, excluding setup and session end.
3. Before confirming, check the selected identities, sizes and digests, the
   removal warning and the proposed new child of the registered directory.
   Require one preview, no execution and no new customer folder. Authorize
   only that reviewed plan. Read every delivered file back from the share,
   compare its SHA-256 with the manifest and check source absence over ADB.
4. End the session. Check the idle screen, discarded workspace and absence
   of previous answers, previews and selections before serving B. Repeat
   the same move for B with a separate approval. Compare both archive trees
   with their respective manifests, including the original directory layout.
5. For recovery use a separate empty test directory and the remaining files
   from A. Substitute only that empty directory for a dry run, then restore
   it. Introduce a conflicting disposable PDF at the target. Check that the
   phone and conflicting bytes survive. Remove only the test conflict and
   review a new plan. Stop a confirmed video move after the first completion.
   Hash the retained originals and require a fresh review and approval before
   resuming. Verify all five deliveries and phone outcomes.
6. Retain redacted measurements only. Keep identifiers, paths, raw logs,
   plan handles, digests and preview data out of the report. Leave deliveries
   intact unless their removal is separately authorized.

## Remaining release checks

Repeat the [specified checks](spec.md#testing-decisions) with two physical
same-model test phones in one running packaged app. Check the native handover
after a real conversation and preview, interrupted cleanup on restart,
USB loss and NAS remount on dedicated test equipment. Replacing a directory
on the mounted share does not exercise a remount. The [automated replay](regression.md)
and [desktop acceptance record](../mobile-optimizer-desktop/acceptance.md)
cover simulations and separate native checks. Neither establishes the entire
packaged hardware path.
