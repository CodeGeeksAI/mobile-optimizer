# Installed CLI plugins

2026-12-22 · [Ticket 16](issues/16-acceptance.md) · [macOS checks](acceptance.md)

Codex CLI 0.179.0 and Claude Code 2.1.335 each installed and listed
`mobile-optimizer@codegeeks-mobile-optimizer` 0.4.0 as enabled. The local
marketplace pointed at the development checkout. Both hosts used temporary
home and configuration directories. Claude Code also reported the local
source folder and listed ten skills.

Both installation caches matched all 115 source files in the two plugin
manifests, commands, skills, generated Codex skills, scripts and data
directories, excluding Python bytecode. The checks below invoked each
cached `scripts/mobile_optimizer.py` directly with a fresh local profile,
the [simulated phone](../../../plugins/mobile-optimizer/tests/fixtures/structured-requests/phone.json)
and the [version 1 contract](../../../plugins/mobile-optimizer/skills/mobile-optimizer/requests.md).

| Input | Observed in both installations |
| --- | --- |
| [English ranking](../../../plugins/mobile-optimizer/tests/fixtures/structured-requests/ranking.json) and “Mostrami i 5 video più grandi” | All five [expected IDs](../../../plugins/mobile-optimizer/tests/fixtures/structured-requests/review.json) matched in order. Sizes were 92, 86, 77, 63 and 49 bytes, totaling 367 bytes. |
| Same English question with the limit omitted from the candidate | `clarify` with `unverified_meaning`. No proposal. |
| Video total from January 1 through January 2, 2024, in Italian and English | Two files, 101 bytes. The total omitted the file list. A separate filtered scan verified the two expected IDs, one on each date. |
| “Copy the five heaviest videos to "Studio Dana"” | The draft resolved the exact registration of a temporary local folder and retained the five ranked IDs. The folder stayed empty. |
| “Pezzi grossi” taught as the Italian ranking | After review and explicit local save, a separate invocation returned the learned filters. A fresh scan with those filters matched the five IDs and 367 bytes. |

The ranked searches, date totals and copy draft all reported partial
coverage with one simulated permission gap. Each reported zero engine
provider calls. The clarification carried no budget. Python audit hooks
observed no socket events or subprocesses other than the fixture ADB
during these checks. Host model usage remained unavailable.

The requests used supplied candidates. Model conversations, live account
billing, USB devices and mounted network storage were outside this check.
See the [macOS checks](acceptance.md) for separate evidence and open gates.
