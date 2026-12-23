# Structured request baseline

2026-12-22 · [Ticket 01](issues/01-replay.md) · `8ea00a5`

The [review questions](../../../plugins/mobile-optimizer/tests/fixtures/structured-requests/review.json)
and separate eight-phrase set were fixed before changing the interpreter.
The [phone fixture](../../../plugins/mobile-optimizer/tests/fixtures/structured-requests/phone.json)
has 17 synthetic files, conflicting date evidence, uncertain images, hidden
marks, two possible network destinations and a permission gap.

The replay checks action, scope, equivalent destination kind, criteria,
actual ordered file identities, uncertainty and bytes against an independent
expectation. It accepts a redundant document category for the PDF fixture.
This explains the difference from the earlier [comparison of identical
JSON proposals](../intelligent-assistant/integration-review.md).

| Configuration | Review examples passed | Separate examples passed |
| --- | ---: | ---: |
| Offline | 16/24 | 4/8 |
| Codex API selected, before dispatch | 16/24 | 4/8 |
| Claude API selected, before dispatch | 16/24 | 4/8 |

No provider request was authorized or sent by this replay. These are the
same cases exercised under three configurations. The corpus integrity
check passed separately. The baseline run yielded 61 passes including
that check and 36 failures.

All seven previously observed UI behaviors were reproduced on the original
checkout. Replacing those assertions with desired behavior gave **0/7**
on that checkout. The cases cover PDF search during a pending or failed
measurement, conflicting sets in Files and Overview, an unrelated capacity
poll, a copy changed to a move and a dated file total. Both manual-mark
cases must ask which set to use. The original Files path silently used
the mark and Overview asked the owner to open Files.

To reproduce the starting point, use an isolated checkout of `8ea00a5`
with just the new test harness, synthetic inventory and fixtures from
ticket 01. Use the same test drivers as the [evaluation](evaluation.md#replay).
Do not count alternate wordings or provider configurations as extra
independent scenarios.
