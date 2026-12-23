# Mobile Optimizer Desktop acceptance record

**NOT READY for release** · 2026-12-21 · [Ticket 31](issues/31-release-acceptance.md)

No candidate tag was supplied or tested. This record covers a development
snapshot with uncommitted changes. The app and both plugin manifests report
0.4.0. No release was published. Any failed or untested required check below
keeps acceptance open.

| Environment | Evidence |
| --- | --- |
| Development Mac | macOS 27.3 (26C62), arm64, developer tools present. Ad hoc app signature, bundled CPython 3.13.18. |
| Phone | Simulated Test Phone reporting Android 15 (API 35). Physical model, OS and USB connection untested. |
| Plugin hosts | Claude Code command files and generated Codex skills checked locally. Live host workflows were not exercised. |
| Providers | Automated checks use scripted responses and a loopback callback. A separate Mac check used an authorized ChatGPT plan and synthetic storage totals. |

## ChatGPT sign-in follow-up

The original browser return failed when the ID token contained a single
audience in an array. The corrected engine accepted the registered client
and saved the session. With the bundled interpreter and development plugin,
the live catalog returned nine models. One authorized plan request returned
the correct 25% free for synthetic measurements and reported 128 total tokens.
No phone data or API key was used. This checked the engine separately from
the desktop UI. The release checks for other providers remain open.

## Development results

All checks in the following table passed in their stated environments. The
first row covers the packaged window. The engine comparison runs the two CLIs
directly. The bridge and UI tests use separate test harnesses.

| Check | Observation |
| --- | --- |
| Relocated macOS app | Strict signature checks passed for the app and interpreter. With an empty PATH, the bundled engine loaded rules, detected missing ADB and requested installation consent without installing anything. It reported the simulated phone as unauthorized. The launched webview reached simulated ADB via the native bridge. |
| Bundled engine and isolated plugin | Both returned the same 20,000 ordered file IDs and coverage gaps with partial status. A separate complete scan produced the same selected file identity and seven bytes. After disconnect, each read its saved storage measurement and answered a local question with the original timestamp. |
| Approval and interruption | Transfer previews made no journal entry. An interrupted pull kept the original and wrote no archive file. Resume required confirmation. Copy produced the expected bytes and retained the source. Move recognized that existing archive and reported removal. |
| Trash and recovery | A fresh simulated source required explicit media approval. Both recovery routes refused missing or reused reviews. Computer recovery worked disconnected. Restore wrote the original bytes to the simulated phone. Both journals showed the same five completed actions and outcomes. The trash copy remained available. |
| Native bridge | Three Rust checks covered absent, unauthorized, offline and ready states, profile isolation, transfer progress, resume, deletion and recovery with simulated ADB. |
| Plugin regressions | 115 focused tests passed. Of 348 screenshots, the 10 excluded and 3 later arrivals survived. The other 338 produced verified copies and journal records. Simulated USB and storage faults blocked unsafe resume on a replaced volume or changed archive. |
| Providers and privacy | Simulated Codex plan denial and usage limits kept the selected billing route. Simulated Claude API replies distinguished denied access, limits and successful answers. Claude plan access was reported as unsupported. Invalid proposals and private literals could not authorize operations. |
| UI regressions | 25 tests across Files, goals, assistant and conversations passed. The English and Italian 20 GB goal showed 20.4 GB initially and 7.5 GB after excluding 2023, leaving 12.5 GB. Tests covered independent approvals, stale replies on profile changes and temporary sessions absent on reopen with the journal intact. |
| Host resources | Both manifests, the nine command guides, generated Codex resources and command inventories in the English and Italian READMEs passed validation. Actual host prompts and actions remain untested. |

The first build attempt could not start FSEvents in the sandbox. The local
callback test also lacked permission to bind a loopback socket. Both passed
when repeated with those permissions. No unresolved failures were observed
in the checks listed here.

The full development checks also covered the three layers together.
`make check` passed with 307 Python tests. `make desktop-check` passed
with 59 UI tests, the production build and 14 native tests. With unrestricted
test concurrency, some simultaneous fixture processes exited on SIGKILL.
The local and CI checks now use two native test threads. Five consecutive
runs passed at that limit before the final conversation checks were added.

### Visual checks

The production frontend ran in headless Chrome with simulated desktop IPC,
the local CLI and invented media. These observations cover browser rendering.
Packaged WebKit rendering and physical preview fidelity remain open.

- Italian light, 1240 × 780. A summer 2024 move selected three files.
  Manually removing June and excluding July left one. Undo restored two.
  Showing WhatsApp files for 2026 did not select them.
- Italian dark. Screenshot deletion opened review with local trash selected
  by default. No file changed. A temporary chat answered a question about
  yesterday’s activity from the local journal.
- English dark, 900 × 600. A partial video name matched two files and the
  exact name matched one. Settings and provider controls were accessible.
- The synthetic MP4 decoded at 160 × 90 and the WAV opened in Chrome.

## Reproduce the local checks

Follow the [development prerequisites](../../../desktop/DEVELOPMENT.md).
From the repository root on Apple Silicon with a GUI session, run the
following commands. The comparison creates temporary profiles, a private
PATH with the test ADB and a separate copy of the standalone plugin. The
fixture recreates the source for each scenario. Reported removals in this
comparison do not establish persistent changes to a real phone.

```sh
make check
uv run plugins/mobile-optimizer/tests/run_tests.py -k 'test_assistant or test_conversations or test_proposals or test_storage_history or test_transfer or test_deletion or test_restore or test_combined or test_selection or test_browser or test_preview'
(cd desktop && npm ci && npm run package:mac)
python3 desktop/compare_engines.py
make desktop-check
cargo test --locked --manifest-path desktop/src-tauri/Cargo.toml -- bridge --test-threads=2
(cd desktop && npm test -- tests/goals.test.tsx tests/assistant.test.tsx tests/conversations.test.tsx tests/files.test.tsx)
```

## Required before release

Repeat the [acceptance examples](spec.md#release-acceptance-examples) on
the actual candidate. Record the date, tag, artifact versions, platform,
architecture, host versions, phone model, OS versions and pass, failure or
blocker for each row. Keep serials, paths, prompts, account details, personal
media and raw logs out of the record.

| Untested gate | Evidence still needed |
| --- | --- |
| Distribution | Verify a matching tagged plugin archive and Developer ID signed, notarized Mac ZIP. Check Gatekeeper, Finder launch and ADB consent, decline, installation and restart on a clean Apple Silicon Mac without Python or development tools. |
| Authorized Android over USB | Use disposable files only. Verify permission guidance, reconnection, large progressive browsing, gaps, date evidence, preview and selection across views, image zoom, video, audio and multipage PDF fidelity. Check English and Italian in both appearances in the packaged app. |
| Real storage and recovery | Check verified copy and move, actual bytes and remaining originals, interrupted USB and NAS verification, safe resume, exclusions and late arrivals, trash, permanent deletion and both recovery destinations. Verify collisions and measured space against the journal. |
| Host parity | Install the same tagged plugin independently in Claude Code and Codex. Repeat the shared scenarios in each host and the packaged app. Compare exact identities locally, approval prompts, effects and journal outcomes. Record only counts and discrepancies. |
| Authorized providers | Exercise eligible ChatGPT access and explicit API billing choices, including Claude API. Verify consent and one request per supported provider, model and usage reporting, local fallback, disconnected profiles and history after relaunch. Separate entitlement, quota and denial from application errors. |

A provider limit leaves the required successful request unverified. Keep
the release blocked until every required gate passes on the same candidate.
