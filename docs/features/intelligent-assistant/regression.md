# Assistant regression replay

Run from the repository root with the usual test dependencies and
[desktop prerequisites](../../../desktop/DEVELOPMENT.md). All inputs are
invented. The tests use fake phones, scripted provider responses, temporary
optimizer homes and local directories standing in for mounted storage.

## Inventory and replay

```sh
runner=plugins/mobile-optimizer/tests/run_tests.py
uv run "$runner" -p assistant_cases --collect-only
uv run "$runner" -p assistant_cases
uv run "$runner" -k 'misspelled_operation and codex'
```

The first command prints a replayable inventory of pytest IDs. The second runs
one representative per scenario and fails collection below 200. The third
shows how to focus on one failure without the inventory filter. Use `make test`
for **all** variants, including both Codex and Claude.

The [inventory rules](../../../plugins/mobile-optimizer/tests/assistant_cases.py)
select assistant workflows by test module. Each test function counts once by
default. Additional cases require a distinct action, constraint, ambiguous
input, invalid response or failure condition. A translated equivalent, an extra
provider, another runner and multiple steps in one conversation add no credit.
For example, “Solo WhatsApp” and “Only WhatsApp” count once. “Fra questi, solo
WhatsApp” counts separately because it restricts a frozen set of file IDs.
When fixing a reported failure, add its concrete input and expected effects
to the relevant test. Extend the inventory keys only for new conditions.

On 2026-12-21 the inventory replay passed **225 cases** in 4.95 s. The table
uses the module names between `test_` and `.py` in the
[plugin tests](../../../plugins/mobile-optimizer/tests).

| Area | Modules and counts | Cases |
| --- | --- | ---: |
| Italian and English requests, corrections and limits of local help | offline_language 53, proposals 65, capabilities 3 | 121 |
| Disclosure, invalid replies and spending limits | disclosure 16, provider_validation 10, assistant_budget 7 | 33 |
| Learning, history and customer separation | assistant_phrases 26, conversations 5, operator 11 | 42 |
| Evidence, dates and exact selections | investigation 10, file_dates 4, selection 5 | 19 |
| Dependent operations and interruption | combined 10 | 10 |

## Desktop measurements

```sh
(cd desktop && npm test -- tests/goals.test.tsx --reporter=verbose --silent=false -t 'teach a new phrase|two same-model')
```

Both [desktop tests](../../../desktop/tests/goals.test.tsx) passed on
2026-12-21. The React tests use a simulated IPC layer to run the plugin CLI.
A DOM observer times submission to the first nonempty request status in jsdom.
This measures one run, excludes typing and setup, and does not measure screen
paint or transfer time on hardware. A click listener counts clicks between
submission and the asserted outcome. Each test checks the request details
and independently verifies the provider callback was never invoked.

| Request | First status | Clicks | Model calls | Tokens | Observed outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| Saved “portami gli scatti in archivio” after a change of files | 1 ms | 1 | 0 | 0 | Replace the previous plan, preview the new camera file, no transfer or destination writes |
| “spostami tutte le foto sulla nas” for customer A | 1 ms | 1 | 0 | 0 | Confirm one plan, two files archived and two removals reported |
| Same sentence for customer B, identical phone model and filenames | 9 ms | 1 | 0 | 0 | Confirm a different plan, two files archived and two removals reported |

Both folders were absent before approval. After ending the sessions the test
read all four destination files and compared their contents with the separate
fixture bytes. The simulated free-space delta was 0 B. For a nonzero usage
control, `test_correction_requires_fresh_consent_and_cannot_repeat` recorded
two scripted calls of 15 input and 8 output tokens each, 46 total. A third
attempt made no call. The truncated response test separately checks that
1,000 reserved tokens can coexist with an unavailable actual count.

## Regression checklist

Use `make test validate` and `make desktop-check` for full coverage. The
[desktop tests](../../../desktop/tests) and [Rust bridge tests](../../../desktop/src-tauri/src)
check the same contracts independently and contribute zero extra cases.

| Report or boundary | Where to replay | Required observation |
| --- | --- | --- |
| Largest videos → latest photos → “ci sono dei pdf?” | goals.test.tsx, “latest photos give way” | Five ranked videos, five photos in a grid, then two PDFs in a dated list with the CLI identities, 200 B and no marks |
| Missing download record | test_file_dates.py, `latest_photos_can_use_capture` | Automatic ranking uses capture evidence. Explicit download date stays uncertain |
| Typos and conflicting instructions | test_offline_language.py, test_provider_validation.py | “Shwo” preserves size and source. Disclosure consent cannot turn “Deelte” into a delete plan |
| Hidden marks and incomplete scans | goals.test.tsx, “seven old images” and “partial bulk” | Only the five new videos reach review. Incomplete results wait for subset review or rescan |
| Stale answers, private history and interrupted sessions | conversations.test.tsx, operator.test.tsx, test_operator.py | A replaced request or customer cannot receive a late reply. Cleanup preserves personal history and isolates paused jobs |
| Denial, hostile names and limits | assistantDisclosure.test.tsx, assistantBudget.test.tsx, test_disclosure.py | Denial keeps help available. Instructions in a filename stay inert. Recovery requires renewed consent or budget |
| NAS approval, remount and interruption | transfer.rs, test_transfer.py, test_combined.py | The bridge matches two photo IDs. A replaced volume blocks execution. A failed transfer stops dependent deletion |

On 2026-12-21 the integrated run through ticket 23 passed `make check`
and `make desktop-check` with 654 Python, 134 desktop and 22 Rust tests.
The inventory is a subset of the Python suite.

## Hardware follow-up

[Ticket 24](issues/24-acceptance.md) tracks the Mac, Android and mounted NAS
checks separately. The automated replay cannot establish physical source
retention, mount identity, recovery or a clean handover on a real workstation.
