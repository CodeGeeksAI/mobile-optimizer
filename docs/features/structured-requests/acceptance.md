# Structured requests on macOS

2026-12-22 · [Ticket 16](issues/16-acceptance.md) · [Specification](spec.md)

The local development build of Mobile Optimizer 0.4.0 for Apple Silicon
includes the 0.4.0 Python engine and bundled CPython 3.13.18. It is signed
ad hoc. This check covers a development candidate based on `8ea00a5`.
It does not certify a notarized distribution or an upgrade of a user's
existing installation.

## Data boundary

One authorized USB Android and a mounted network share were available.
A dedicated local profile used a test-only ADB wrapper that restricted
enumeration, date lookups and reads to a newly created test folder.
It passed the commands through to the physical phone and restricted
removal to approved files with a separately verified copy on the share.
No changes to the normal engine or personal library were needed for isolation.

The fixture comprised seven dated JPEGs, seven MP4s and one PDF.
Each file had a distinct size, with 158,628 bytes in total. The images
and videos have different orderings by name, time and size. The source
manifest was checked before the first transfer. No device serial, path,
private file, access token or personal conversation is included here.

## Search and preparation

| Check | Observation |
| --- | --- |
| First submission in the macOS window | The input showed progress and Stop before the results arrived. |
| Five largest videos | File numbers 04, 02, 05, 01, 06 in order, 34,160 bytes. |
| Latest five photos | File numbers 07, 06, 05, 04, 03 in order, 66,956 bytes. |
| PDF then “copiali” | One PDF of 2,462 bytes, then one check mark, Copy active and a folder choice. |
| “Copia le 5 immagini più grandi” | File numbers 02, 04, 01, 06, 03. Five checks, 97.9 KB in the UI and a short answer. The PDF was gone. |
| November 2026 images to PC | Seven images with capture metadata. Copy requested a PC folder because none was registered. |
| Two largest images to a network drive | Correct registered folder with an unrelated name. Two files, 52.2 KB, one pending confirmation. Cancel left the files unchanged. |
| Bundled engine via CLI | Matched ordered file IDs for English video ranking, Italian photo and PDF searches, and a named transfer candidate. A 2026 photo total measured 115,342 bytes. All five candidates reported zero provider calls. |
| Saved owner phrase | Reviewed and saved a synthetic phrase in the isolated profile. Its next use produced the five-video ranking offline. |

A test initially found no images for November despite available capture
dates when Android lacked a download record. A regression test reproduced
the issue. The corrected library query uses verified capture evidence for
identifiable photos. An explicit download request still requires download
evidence.

## Live provider

The packaged CLI ran the three authorized synthetic requests on the
existing ChatGPT plan using `gpt-6.3-astra`. Each disclosure was reviewed
before submission. The client supplied a fabricated identity and synthetic
capacity to the engine separately from the USB test. Only the data in the
second column was disclosed as user input.

| Question type | Disclosed input | Result | Input + output tokens | Wait |
| --- | --- | --- | ---: | ---: |
| Capacity | Percentage question and invented total/free byte counts | 25% free, checked against the local calculation | 99 + 9 | 6,606 ms |
| Unfamiliar search | “I'd like to see the five bulkiest videos” | Video ranking, limit five | 229 + 70 | 3,770 ms |
| Assisted copy | “the five heaviest videos” | Verified filters only. Local validation restored Copy and the synthetic destination. | 224 + 70 | 3,369 ms |

Total reported usage was 701 tokens across three calls. No live API billing,
Claude inference, credential rejection or account recovery was exercised.
The separate automated suite uses scripted responses for failure cases.

## Host and operator isolation

Both [locally installed plugins](host-checks.md) matched the checkout.
The 82 engine scripts and data files in the rebuilt app matched the same
source files byte for byte. The macOS smoke check launched a relocated
bundle with simulated missing tools and authorization states.

In the same app process, the first customer marked two images on the
physical Android. Ending that session hid the workspace. The second
customer used a simulated serial and inventory, reporting the same phone
model. This substitution was agreed with the owner. Five new test files
appeared with no previous request, old preview, old file or check mark.
Only the professional shortcut panel was available. With a PDF checked,
the app was closed during the session. It reopened at the empty operator
screen. The next session showed the PDF unchecked and zero selections.
The owner's saved phrase still returned the five correct videos after
returning to personal mode. A second physical USB device was not available.

## Move, interruption and recovery

All operations here used the local controls with the assistant disconnected.
A request to move the seven videos to a network folder brought up the
review. After one confirmation a test wrapper failed the second ADB pull.
The UI paused at 1/7. Independent SHA-256 checks verified one archived file
and the 14 remaining originals. The cable stayed attached.

While paused, the dedicated test folder was moved aside and an empty
folder substituted at exactly the same path. Resume refused the new folder
and left it empty. Restoring the original directory produced a fresh
review. Only a separate confirmation resumed the job. Activity showed
seven successful copies and seven removed originals. Independent hashes
confirmed all seven videos and eight remaining source files.

The first run also exposed an obsolete paused summary beneath the completed
result. A failing desktop regression reproduced it. The fix dismisses the
old summary for that specific plan and refreshes the inventory when a
completed move is closed.

The rebuilt app repeated the interruption on the seven photos. After
resuming, one result showed seven copies and seven removed originals.
There was no leftover paused report. Closing the result refreshed Files
to one unmarked PDF. Both preview pages rendered. “Move all PDFs to the
network drive” selected that PDF, resolved the registered destination
and completed with one confirmation.

The final scan was complete with zero files and zero marks. Activity
showed 15 completed, zero partial, zero failed and zero unknown records.
Independent SHA-256 verification matched all 15 originals on the NAS,
158,628 bytes in total. The empty test folder was removed from Android.
The test archive remains on the NAS.

## Remaining release checks

The agreed simulated second customer covers UI state and identity changes.
It leaves the physical two-phone release check open. The installed host
checks exercised each plugin entry point with supplied candidates. They
did not measure an interactive model conversation inside either host.
Live provider coverage is limited to the three authorized plan requests.
Other billing routes and live rejection or recovery remain unverified.
The interruption and folder substitution checks used real files with
fault injection, without unplugging the cable or unmounting a shared volume.

## Final automated checks

After the resume fix, `make desktop-check` passed 202 desktop tests and
27 native tests, TypeScript, the frontend build and Rust formatting.
`make check` passed 1,080 Python tests, lint, workflow checks and resource
validation. The last package smoke test and both isolated host checks
passed with identical engine files.
