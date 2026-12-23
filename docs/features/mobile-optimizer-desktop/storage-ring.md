# Storage 02 · Anello

**Implemented** · [Implementation tickets](#implementation-tickets) · [Desktop specification](spec.md#find-and-inspect) · [Existing storage behavior](issues/04-storage.md)

The owner should be able to answer three questions at a glance. How much
space is free? What fraction of the phone is in use? How much of that data
could Android actually list?

## Scope

Use **02 · Anello** for live and saved Storage reports. The desktop-wide
visual update extends its surfaces, spacing, focus treatment and category
colors to the other views. Keep the native window, navigation, assistant
actions and approval steps. Overview retains its linear capacity indicator.
The design comparison controls stay outside the app.

[Storage.tsx](../../../desktop/src/Storage.tsx) composes the report sections.
[storage.css](../../../desktop/src/storage.css) controls their layout.
[style.css](../../../desktop/src/style.css) defines the shared theme and panel
dimensions. The report reuses [StorageReport](../../../desktop/src/storageReport.ts),
existing IPC, [size conversion](../../../desktop/src/i18n.ts) and Lucide icons.
It needs no new device calls, dependencies or changes to the report schema.

## Reading order and layout

Use the selected mockup `02-Anello.png` at 1520 × 1080 logical size.
Its 3040 × 2160 export is 2×.
All dimensions below are CSS pixels. Let content determine card height.

| Area | Wide layout | Content |
| --- | --- | --- |
| Header | Full width | **Internal storage** on the left. Clock, measured time and **Refresh** on the right. |
| Summary | 58% left, 42% right | Capacity ring with three values on the left. **Accessible files** on the right. Align card tops and bottoms. |
| Detail | 68% left, 32% right | Stack **Files by type** and **Heaviest folders** on the left. Top-align **Cached Android categories** on the right. |
| Below the detail | Full width | Keep **Largest files** when present, including path, type, modified date (UTC) and size. |

Use two independent grids. Split the space remaining after the gap. At the
reference size use 32 px side insets, 20 px gaps, 22–26 px card padding,
16 px corners and a 1 px border. In light mode use a pale blue-gray surface
behind white cards. Use the existing dark surfaces, high-contrast text and
theme-specific accent colors in dark mode. Keep the system font. Aim for
28 px section title, 19 px card titles and 14–15 px table text.

| Light appearance | Reference colors |
| --- | --- |
| Report surface and cards | `#F6F8FC` and `#FFFFFF` |
| Used arc and swatch | Blue `#376EEE` |
| Free track and swatch | Mint `#B1ECE2` and `#83DECD` |
| Refresh background | `#E5EEFF` |

Size the layout against the report's available width **after** the sidebar
and insets. At 1240 × 780 keep both grids side by side, reduce padding and
shrink the ring before reducing the numbers. Below 880 px of report width,
stack capacity, measured files, types, folders, Android estimates and largest
files in that order. At the 900 × 600 minimum window, allow vertical scrolling
inside the existing content pane. Wrap the header, long paths and translated
labels. Hide decorative row bars first if space runs out. Keep numbers and
units together. Avoid horizontal page scrolling and nested scroll regions.

## Capacity and measured files

### Device capacity

Replace the Storage progress bar with a circular gauge. Draw the blue used
arc clockwise from 12 o'clock on a mint free-space track. At the reference
size use a 184 px outer diameter and a 19 px stroke. Scale down to about
140 px in tighter layouts. For a mixed reading, use narrow separators in the
card color without masking a small nonzero arc. Use a single continuous
color at either endpoint.

- Use `used_bytes / total_bytes` for arc length. Format that ratio as a
  percentage with one decimal place in the center, with **Used** beneath.
  Keep the raw ratio until rendering. Never divide the displayed GB values.
- If total is zero or the ratio is invalid, show a neutral ring and a
  localized **Unavailable** label. Retain valid byte readings. Never infer
  capacity from file rows or Android estimates.
- To the right, show **Free**, **Used**, **Total** in three rows with thin
  dividers. Bind them to `free_bytes`, `used_bytes`, `total_bytes` respectively.
  Use mint and blue swatches for the first two, a drive icon for the last.
  Right-align values at about 30 px bold, with smaller muted units. Center
  the percentage at about 32 px bold.

### Measured files

Put **Accessible files** and the actual report `root` with a folder icon on
the first line. Show **Files** (`files.count`) and **Size** (`files.bytes`)
as two large values, separated by a vertical rule. Aim for 38 px digits
and 24 px units. Display the reported values even when the scan is partial.
They describe only what was listed under that root. They cannot establish
how much space an operation would free.

| `files.status` | Required presentation |
| --- | --- |
| `complete` | Show the measured values. For zero files, show zero, **0 B** and the existing empty message. |
| `partial` | Keep the values and place an info button beside the title, even for zero matches. Explain that Android may restrict folder access and totals include only accessible files. |
| `unavailable` | Explain that Android could not list this folder. Render missing values as unavailable and omit empty tables. Keep independent capacity and cache data. |

Use **File accessibili** in Italian. Show the explanation on hover, focus
or activation. Escape dismisses it. Keep folder and connection failures visible
without interaction. A missing count or size never becomes zero.

## Detail and scale

- **Files by type** uses `files.categories`. Show a tinted icon and localized
  type, file count, a comparison bar and size. Use blue for images, violet
  for videos, slate for other, amber for documents and teal for audio. Provide
  a neutral fallback icon and preserve unknown names.
- **Heaviest folders** uses `files.folders`. Use a folder icon, full path,
  count, soft blue comparison bar and size. Keep the same column alignment
  as the type table. Let long paths wrap.
- Scale each table independently by `row.bytes / maxRowBytes`. A 6 GB row
  beside a 20 GB row fills 30% of its track. Use a 7 px rounded track, up
  to 152 px wide. Draw no fill for zero or an all-zero set. A positive
  subpixel value may use a 1 px mark. These bars compare byte sizes within
  one table. They never represent shares of phone capacity.
- **Cached Android categories** uses only `android_categories.rows`. Use a
  distinct heading, icons, separators and right-aligned sizes. Explain that
  Android refreshes estimates roughly daily and that the exact age and
  omitted categories are unknown. Keep reported zeros. For `unavailable`,
  show the existing missing-estimates message. Never add cache values to
  the measured totals or associate them with the scan timestamp.
- Preserve report order and all returned rows, including `files.largest`
  below the reference viewport. Omit empty ranking tables. Retain semantic
  table names and column headers. Keep each bar inside the size cell.

## Numbers and accessibility

Use the active app language for labels and numbers. Format **every** count
with `Intl.NumberFormat(language, { useGrouping: true })`, including four-digit
counts. Reuse the current 1024-based size conversion and rounding, with one
decimal above bytes. Use tabular digits, right-align numeric table headers
and cells, and preserve the accessible reading of a number with its unit.

| Example | English | Italiano |
| --- | --- | --- |
| Free / used / total | 123.0 GB / 101.8 GB / 224.8 GB | 123,0 GB / 101,8 GB / 224,8 GB |
| Ring | 45.3% Used | 45,3% In uso |
| Accessible files | 10,000 · 26.1 GB | 10.000 · 26,1 GB |
| Type count | 7,093 | 7.093 |

Expose the percentage and its meaning once as text. Hide decorative SVG,
swatches, bars and icons from assistive technology. Keep the coverage
explanation available by keyboard. Give Refresh a visible keyboard focus.
Do not turn report rows into controls or require hover to read data.

## Report lifecycle

Keep the current `storage_report` and `saved_storage_report` paths. Display
`measured_at` as a semantic time in UTC, including seconds. During refresh
clear the previous measurement and assistant context through `onReport`,
disable repeat refresh and announce progress. Publish one consistent result
for the active serial. Ignore stale responses after a profile change or
disconnect. Announce a failure and allow retry without mixing snapshots.

Offline, label the saved report, retain its original time and hide Refresh.
Distinguish a missing saved report from an unreadable one. Viewing,
refreshing, resizing and changing language or theme must never trigger
inference, create a selection or change anything on the phone.

## Implementation tickets

The existing [storage report](issues/04-storage.md) and [offline reports](issues/21-offline-reports.md)
provide all required data. Tickets 32–35 can start independently. Each includes
its own tests. Ticket 36 assembles the report and verifies the complete view.

| Ticket | Blocked by | Recommended model | Thinking |
| --- | --- | --- | --- |
| [32 Read free and used space on the capacity ring](issues/32-storage-capacity.md) | None | `gpt-6.2-sol` | `medium` |
| [33 See which files Android could measure](issues/33-storage-measured-files.md) | None | `gpt-6.2-sol` | `medium` |
| [34 Compare file types, heavy folders and large files](issues/34-storage-rankings.md) | None | `gpt-6.2-sol` | `high` |
| [35 Distinguish cached Android estimates from measured sizes](issues/35-storage-android-estimates.md) | None | `gpt-6.2-sol` | `medium` |
| [36 Read and refresh the complete Storage report at any window size](issues/36-storage-report-layout.md) | 32, 33, 34, 35 | `gpt-6.3-astra` | `high` |

## Acceptance

Extend [the existing Storage tests](../../../desktop/tests/storage.test.tsx)
with simulated reports. Run `npm test -- tests/storage.test.tsx` from
`desktop/` for the focused check and `make desktop-check` from the root for
the full desktop check.

- [x] With `total_bytes = 241377162035`, `used_bytes = 109306917683`,
      `free_bytes = 132070244352`, `files.count = 10000` and
      `files.bytes = 28024661606`, reproduce the summary in both languages.
      Changing file coverage, measured bytes or cached rows leaves the ring unchanged.
- [x] Cover 0%, 100%, zero total, a small positive row, an all-zero table,
      grouped counts, long paths and an unknown category.
- [x] Verify complete, partial with and without results, unavailable, cached
      zero, missing estimates, refresh failure and retry, late responses,
      saved reports and a profile with no saved report.
- [x] Keep all rankings and their order. Verify accessible labels, keyboard
      focus and that no assistant request or phone mutation occurs.
- [x] Inspect light and dark appearances in English and Italian at 1520 × 1080,
      1240 × 780 and 900 × 600. Check for clipping, overlapping units and
      unexpected horizontal scrolling.

## Desktop visual checks

Checked on macOS with simulated IPC and the reference byte counts. The
window sizes below are logical pixels. Each pass covers both Chromium and
a macOS WKWebView with the same frontend. The written design dimensions
and palette were used because the reference PNG was absent.

| Window | English light | English dark | Italian light | Italian dark | Layout |
| --- | --- | --- | --- | --- | --- |
| 1520 × 1080 | Pass | Pass | Pass | Pass | Both grids, 184 px ring |
| 1240 × 780 | Pass | Pass | Pass | Pass | Both grids, compact padding |
| 900 × 600 | Pass | Pass | Pass | Pass | One column, 140 px ring |

Both engines showed the expected card positions and one report request per
opening, with no horizontal overflow. Chromium checks included visible
keyboard focus on Refresh, heading order, aligned units, wrapped paths
and scrolling to the last row. The minimum measured Storage text contrast
was 5.05 to 1 in light mode and 5.14 to 1 in dark mode. Separate checks
covered the ring at 0%, 0.1%, 99.9% and 100%.

The same Chromium matrix covered Overview, file list, grid, filters, copy
setup and review, Activity, local trash, Settings and expanded preferences,
conversations, privacy, provider settings, connection guidance and the
operator waiting screen. Additional checks covered editing the phone name,
the offline report, move setup and both deletion reviews. Approval started
unchecked and confirmation stayed disabled. No file operation ran.

The packaged Apple Silicon app reached simulated ADB through the native
bridge. These checks do not cover a physical phone, live AI, VoiceOver
or a signed distribution build.
