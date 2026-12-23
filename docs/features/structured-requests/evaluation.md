# Structured request evaluation

2026-12-22 · [Ticket 15](issues/15-evaluation.md) · [Starting measurements](baseline.md)

## What changed

The same four goals were exercised through 24 review inputs and eight
[held-out variants](../../../plugins/mobile-optimizer/tests/fixtures/structured-requests/holdout.json).
Each row below applies separately to offline mode, Codex API selected and
Claude API selected. All three ran locally without permission to dispatch.
A wrong action, clarification or disclosure prompt on a complete goal counts
as a failure. No model was contacted.

| Wording | Baseline `8ea00a5` | First evaluation | After correction |
| --- | ---: | ---: | ---: |
| Review IT | 11/17 | 17/17 | 17/17 |
| Review EN | 5/7 | 7/7 | 7/7 |
| Held out IT | 1/4 | 4/4 | 4/4 |
| Held out EN | 3/4 | 3/4 | 4/4 |
| Wrong outcomes out of 32 | 12 | 1 | 0 |

The first run on unseen wording scored **7/8**. “Which five videos take
up the most space?” triggered a clarification offline and a disclosure
preview with either API selected. The search grammar now accepts “which”
without a linking verb. Separate tests check another category and a missing
count. The eight inputs now run in ordinary CI. The final 8/8 measures
regression coverage after seeing the inputs.

The seven UI reproductions went from **0/7 to 7/7**. PDF lookup works during
a pending or failed storage measurement. Both Files and Overview ask which
set to copy. A capacity poll preserves a pending search. Switching to Move
leaves the uncertain image out of review. The inclusive two-day video total
is 101 B over two files with partial coverage.

## Outcomes and effects

Counts below are IT / EN. Two additional bilingual controls ask for a
November copy without a year and a visual search for the sea. A dash means
the route was outside that control. A success ends at the requested search
or local draft. It grants no approval.

| Route | Successful goals | Asked year | Unsupported content | Wrong | Unnecessary calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Offline CLI | 21 / 11 | 1 / 1 | 1 / 1 | 0 / 0 | 0 / 0 |
| Codex API selected | 21 / 11 | 1 / 1 | 1 / 1 | 0 / 0 | 0 / 0 |
| Claude API selected | 21 / 11 | 1 / 1 | 1 / 1 | 0 / 0 | 0 / 0 |
| CLI host candidate | 21 / 11 | — | — | 0 / 0 | 0 / 0 |

The [CLI replay](../../../plugins/mobile-optimizer/tests/test_request_replay.py)
runs the plugin with a 17-file inventory and a permission gap. It checks
scope, operation, destination kind, criteria, ordered identities, uncertain
files and bytes against the [expected results](../../../plugins/mobile-optimizer/tests/fixtures/structured-requests/review.json).
The host supplies the explicit document category when the question names
documents. The engine adds media review. An unregistered target remains
unresolved. Host model usage is unavailable. The engine made zero calls.

| Goal | Verified files | Bytes | Distinguishing evidence |
| --- | ---: | ---: | --- |
| November images to computer | 3 | 134 | One uncertain image separate, conflicting October capture excluded |
| Five largest videos | 5 | 367 | Size order differs from capture order |
| Last two recordings to network | 2 | 123 | Camera capture dates take precedence over names |
| PDFs | 2 | 200 | Final suffix ignores case and excludes `.pdf.jpg` |

## Desktop measurements

The [React tests](../../../desktop/tests/goals.test.tsx) use mock IPC and
the real CLI. Each ranking run checks the visible filters, 367 B, no marks
and the five ordered IDs against an independent unfiltered scan. The
[separate native test](../../../desktop/src-tauri/src/assistant/search.rs)
round-trips the host request through Rust and checks all five identities.
The host suggestion in React is injected by the test. The
[scripted providers](../../../plugins/mobile-optimizer/tests/fixtures/bridge/assisted.py)
receive only the reviewed question. Each returns a 15-input, 4-output
receipt after consent. Separate stream tests exercise the adapters.

| Ranking route | Success IT / EN | First status IT / EN (ms) | Clicks per turn | Calls per turn | Engine tokens per turn |
| --- | ---: | ---: | ---: | ---: | ---: |
| Offline | 1 / 1 | 127 / 128 | 0 | 0 | 0 |
| Host candidate | 1 / 1 | 113 / 126 | 0 | 0 | 0 |
| Scripted ChatGPT plan | 1 / 1 | 129 / 154 | 1 | 1 | 19 |
| Scripted Codex API | 1 / 1 | 111 / 119 | 1 | 1 | 19 |
| Scripted Claude API | 1 / 1 | 141 / 92 | 1 | 1 | 19 |

All ten rankings completed with zero wrong outcomes and zero unnecessary
calls. Timing measures one jsdom run from form submission to the first
nonempty request status, including synchronous test IPC. Clicks exclude
typing, Enter and account setup. These measurements cannot establish screen
paint or provider latency. The starting review has no matching ranking times.

The [earlier offline measurements](../intelligent-assistant/regression.md#desktop-measurements)
used the same instrumentation. First status for the Italian shortcut was
1 ms then 2 ms, and for the two Italian customer archives 1/9 ms then
1/1 ms. Each still took one click with zero calls and tokens. The shortcut
replaced a plan without copying. Each customer approved a distinct archive.
The tests checked all four destination files against the original fixture
bytes and two reported removals per customer.

## Replay

From the repository root with the [desktop prerequisites](../../../desktop/DEVELOPMENT.md)
and dependencies installed, run the following checks.

```sh
runner=plugins/mobile-optimizer/tests/run_tests.py
uv run "$runner" -p assistant_cases -vv
uv run "$runner" -k 'request_replay or test_offline_language or test_activity or test_combined or test_transfer or test_meaning or test_assisted_transfer or test_provider_streams'
(cd desktop && npm test -- tests/goals.test.tsx --reporter=verbose --silent=false -t 'structured request replay|ranking replay|host candidate displays|assisted transfer|two same-model|teach a new phrase')
cargo test --locked --manifest-path desktop/src-tauri/Cargo.toml --lib -- assistant:: transfer:: --test-threads=2
make validate
```

The [existing inventory](../../../plugins/mobile-optimizer/tests/assistant_cases.py)
passed 256 representatives, up from 225 in the previous report. The focused
runs passed 481 Python variants, 23 React tests and 13 native tests.
These overlap the inventory. Translations, providers, turns and repeated
executions add no independent scenarios. The interruption checks cover USB
and mount loss, verified copies, uncertain removal, retained originals,
fresh resume approval and reconciliation with Activity.

Run `make check` and `make desktop-check` before release. A dropped
constraint, unapproved write, customer leak, remote draft or unexpected
offline call blocks acceptance. Both plugin manifests, npm and Cargo
manifests and locks agree on 0.4.0 before release automation. Generated
skills, marketplaces, resources and bilingual command lists passed
`make validate`. Keep the desktop and plugin from the same revision.
[Ticket 16](issues/16-acceptance.md) records package and live checks
separately. No hardware, real account or physical mount was used here.
