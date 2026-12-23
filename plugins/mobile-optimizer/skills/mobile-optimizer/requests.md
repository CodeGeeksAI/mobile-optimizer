# Structured requests, version 1

In Codex or Claude Code use the current host model once. Supply the original
question verbatim and a separate suggestion. Get the serial from the active
phone, outside the suggestion. Pipe a single JSON object to the existing
`--serial "<serial>" --json assistant propose` command. Use a JSON encoder
and standard input. Never interpolate the owner's words in shell code.

```json
{
  "question": "Show me the top 5 videos by size",
  "candidate": {
    "version": 1,
    "kind": "request",
    "action": "show",
    "scope": "library",
    "criteria": {"category": "video", "largest": 5}
  }
}
```

Omit `--provider`, `--billing` and `--confirm`. The plugin checks this
suggestion locally and never calls a model to translate it again. The
existing question-only proposal and local follow-ups remain available.

## Request fields

The two envelope fields above are required. The JSON input limit is 16,384
characters, including whitespace. Use a nonblank printable question of
at most 1,600 characters. Every object is closed. Omit absent fields.
Duplicate keys, nulls, floats and strings standing in for numbers fail
validation. Version is the integer 1. Kind is the literal `request`.

The CLI supplies the host origin. A candidate cannot select an origin,
provider, billing method, customer, phone or tool. It cannot provide paths,
commands, measurements, approvals, file identities or plan identifiers.
The desktop's local candidate bridge accepts public `show` filters.
External providers cannot submit a host request.
Saved phrases and local rules use the local proposal route and grant no
authority to act.

For `show`, all five candidate fields in the example are required.
`scope` must be `library`. A new search inherits no marks or earlier
filters. Include at least one of the following optional criteria.

| Field | Type and meaning |
| --- | --- |
| `category` | One installed file category string from `files scan --help`, such as `video`, `image`, `photo` or `document`. |
| `source` | One installed source string from `files scan --help`, such as `camera`, `whatsapp`, `telegram` or `downloads`. |
| `extensions` | Array of 1–32 final suffix strings. Each may start with a dot followed by 1–255 word characters, with `+` or `-` also allowed after the first character. Case is ignored. |
| `min_bytes`, `max_bytes` | Inclusive integers from 0 to 9,007,199,254,740,991. Minimum cannot exceed maximum. One GB means 1,073,741,824 bytes. Preserve strict comparisons by adding or subtracting one byte. |
| `date_from`, `date_to` | Inclusive calendar day strings in YYYY-MM-DD format, in chronological order. |
| `exclude_month`, `exclude_year` | Integers in 1–12 and 1–9999 respectively. |
| `date_basis` | One of `auto`, `capture`, `acquisition`, `app-file`, `download`, `modified` or `filename`. Only with a date, date exclusion or `latest`. |
| `largest`, `latest` | At most one. Integer 1–9999, in descending size or date order. |

Only include constraints explicitly supported by the question. Keep private
literals in the local workflow. A valid shape alone cannot change a view.

When a `show` request returns `clarify` with an `interpretation`, present
its exact filters and ask the owner whether to use just those filters.
Keep the view unchanged while waiting. Only if the owner chooses that
meaning, repeat the same question and candidate on the same phone with
one additional **envelope** field, `review`. Copy the 64-character string
from `interpretation.review`. Never add it inside the candidate. A changed
question needs a fresh interpretation. No file operation is approved.

## Transfer drafts

Use `prepare` for an explicit copy or move from the library. Include the
same five fields as for `show` and the required `operation`, either `copy`
or `move`. Include `destination` only when the question specifies one.

```json
{
  "question": "Copia sul disco di rete gli ultimi due video registrati",
  "candidate": {
    "version": 1,
    "kind": "request",
    "action": "prepare",
    "operation": "copy",
    "scope": "library",
    "criteria": {
      "category": "video",
      "source": "camera",
      "date_basis": "capture",
      "latest": 2
    },
    "destination": {"kind": "network"}
  }
}
```

The only destination field is `kind`. Use `network` or `computer` for
a generic request and `alias` for an explicit name. The engine gets the
name from the original question. Never put a name or path in the candidate.
If the verb is ambiguous ask the owner to choose Copy or Move. Keep
references to displayed or marked files in the local selection workflow.

Read `evidence.destination.status`. For `choose` or `unresolved`, keep
the filters and ask the owner to choose or reconnect a folder. A `ready`
registration identifies a local match when measured. Follow the ordinary
/mobile-files workflow to recheck the files, set uncertain images aside
before removal and prepare a fresh review with the returned alias and kind.
No plan has been created. Approval is separate.

On desktop, only the file description may be sent for interpretation
after disclosure review. A `filters` receipt carries `verified_filters`
with public `criteria` and a local `binding`. Only the offline engine can
revalidate it against the original question, phone, session and view.
Decline sharing to edit the filters manually without applying them.

## Outcomes

Read the report's `data` object. The version is 1. Host requests have
`provider`, `billing` and `host_usage` set to null. Report host usage as
unavailable. The local `budget`, when present, covers only the engine's
calls, tokens, wait in milliseconds and local consultations.

| Status | Reason | What to do |
| --- | --- | --- |
| `proposed` | `ready` | Present the locally validated `proposal` and measured `evidence`. |
| `invalid` | `invalid_candidate` | Check the fields, version and channel. |
| `clarify` | `unverified_meaning` | Ask about the unverified constraints. Preserve the existing view. |
| `clarify` | `result_limit` | Ask for a narrower query. No truncated view is returned. |
| `redirect` | `unsupported` | Check the installed capabilities through a help question. |
| `redirect` | `device_unavailable` | Check the connection using `doctor`. |

For a ready search, the proposal contains `action` and normalized
`criteria`. Evidence contains the local serial, UTC `measured_at`,
`coverage` (`complete` or `partial`), integer `gap_count`, `count`, `bytes`
and `uncertain`, and up to 50,000 ordered `files`. Each reference contains
a local `id`, a byte `size` and a `modified` timestamp in Unix seconds.
Recheck all three against this phone's scan before showing names. State
the coverage. A partial zero covers only the accessible files. Missing
evidence means unknown. A review and separate approval are still required
for any subsequent operation.

## Read-only goals

Use the same envelope with `version`, `kind` and one of the following
`action` values. Include exactly the listed additional candidate fields.
Use the active phone's serial. Keep the current view and marks.

| Action | Required additional fields | Evidence |
| --- | --- | --- |
| `total` | `scope` set to `library` and `criteria` as for `show` | `answered` with scan time, normalized filters, count, bytes, uncertain count and coverage. No file list. |
| `history` | `source` set to `saved` or `activity` and a `period` as below | `answered` with the latest saved free-space measurement or journal summary for this phone in the period. |
| `slowness` | None | `investigated` with available storage, RAM, battery temperature and sampled CPU usage. Spot checks cannot prove a cause. |
| `reclaim` | Integer `target_bytes` from 1 to 9,007,199,254,740,991 and `exclude_photos` set to the boolean `true` | `investigated` with eligible internal file bytes, overlaps, excluded images, a move estimate and any shortfall. |

For `history`, use `today`, `yesterday` or an object with both `date_from`
and `date_to` in YYYY-MM-DD format, inclusive in the local calendar.
Use `latest` only for an unbounded saved measurement and `all` only for
all recorded activity. A missing measurement means unknown.

For example, “How much space will videos from 2025 use?” calls for
`total` with `{"category":"video","date_from":"2025-01-01","date_to":"2025-12-31"}`
as the criteria. Read the local `answer` and `evidence` or
`investigation.checks`. Include the measurement time and any coverage
gaps. Distinguish estimates from measured sizes. Copying alone frees zero
bytes. Show any pending checks on `limit` and ask before continuing.
A subsequent move or removal requires its own review and confirmation.

## Maintenance views

Use the version 1 envelope above. Keep the original question intact.
For example, “Quali app non uso da sei mesi?” uses this candidate.

```json
{"version":1,"kind":"request","action":"apps","filter":"unused","months":6}
```

A ready proposal opens the same editable view as the corresponding manual
control. Use the existing read-only command on the active phone to obtain
results. Keep file selections, exclusions and independent reviews intact.
No view authorizes a change. If any condition is ambiguous or unsupported,
clarify the full request before trying again.

| Action | Accepted fields | Local workflow |
| --- | --- | --- |
| `apps` | `filter` is `all`, `preinstalled` or `unused`. Only `unused` takes exactly one of `days` or `months` (integer 1–9999). Use 60 days when unspecified. | Run `apps list --summary --unused-days` with the returned inclusive day count, or zero for all apps. Count unknown usage separately. |
| `cleanup` | Optional `group` from the list below. | Inspect the requested group using /mobile-cleanup. Keep individual file rows local. |
| `health` | Optional `indicator` of `battery_condition`, `temperature_c`, `charge_percent`, `available_ram_bytes`, `uptime_days` or `patch_age_days`. | Read current values with `health --summary`. |
| `performance` | None. | Use `performance report --top 5 --redact-processes`. Use `slowness` for the combined spot checks. |
| `diagnostics` | Either `days` (7, 30 or 90, default 30) or both inclusive dates `date_from` and `date_to`. | Use `diagnostics --days` or `diagnostics --from … --to …`. Saved readings remain available offline. |

Calendar months count back from today's local date, clamping the day to
the last day of the target month. The engine converts that interval to
editable days. Missing usage records cannot establish inactivity.

Cleanup groups are `thumbnail-cache`, `app-caches`, `temp-files`,
`gallery-bin`, `whatsapp-sent`, `app-installers` and `empty-folders`.
Keep APK file searches in Files. A cleanup group opens for inspection.

For a dated question about a single reading, set both dates to that local
day in YYYY-MM-DD format and add `metric` of `temperature_c`, `cpu_percent`
or `available_ram_bytes`. The local `answer` identifies the last available
measurement on that day or reports a gap. Never present it as a live sample.

Keep app names, packages, usage records, processes, paths and identifiers
local. An optional storage explanation uses the existing disclosure preview
and only relevant aggregates. Declining it leaves the local views available.

## Editable plans and individual reviews

Use the same version 1 envelope. The engine checks the entire question,
including exclusions. For “Liberami 10 GB senza toccare le foto” use this
candidate for a combined plan.

```json
{"version":1,"kind":"request","action":"space","target_bytes":10737418240,"exclude_photos":true}
```

| Action | Required additional fields | Local workflow |
| --- | --- | --- |
| `space` | Positive integer `target_bytes` and boolean `exclude_photos`. | Use /mobile-cleanup to measure the combined plan. Preserve all exclusions, coverage gaps and existing choices. Review one step at a time. |
| `analysis`, `priorities` | None. | Use the phone analysis in /mobile-doctor. For priorities reuse current findings for this phone and session. Present up to three first. |
| `uninstall`, `clear-data` | `target` as written by the owner. | Use /mobile-apps with the locally resolved package. Require one exact package or unique observed name and explicit intent. Ask what “reset” means. |
| `restore-access` | `target` with the exact removed package. | Use /mobile-apps with the eligible local record. Explain that deleted data stays lost. |
| `trim-caches`, `kill-background`, `compile` | None. | Open the corresponding /mobile-performance review. Cache trimming applies across apps. |
| `animations` | String `scale` of `0`, `0.5` or `1.0`. | Review the previous and proposed durations in /mobile-performance. |
| `restore-animations` | None. | Use the latest eligible local record in /mobile-performance. |

Use `slowness` for “Why is my phone slow?”. Report unavailable checks and
explain the limits of a single sample. For a file-only estimate, such as
“Free 20 GB from files only without losing photos”, use `reclaim`.

Keep every app and recovery lookup local. Never infer a package from a
similar name, pass a record or plan ID in a candidate, or run journal text.
If a condition cannot be represented, explain the limitation and clarify
before opening any review. A typed “yes” cannot apply a change.
