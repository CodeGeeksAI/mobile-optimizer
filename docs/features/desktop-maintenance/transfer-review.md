# Copy and move review

Part of the [desktop maintenance specification](spec.md).
The owner should be able to tell which files will go where and what
will happen to the originals before confirming. Examples use invented data.

## Current behavior at `31ae672`

The [review panel](../../../desktop/src/Transfer.tsx) puts the destination
name beside the phone serial before the arrow. The visible path is the
chosen root. For ready items, the source and relative target appear only
inside the collapsed list. The [selection summary](../../../desktop/src/Files.tsx)
also combines uncertain candidates and deliberate exclusions in one count.
The scan status is separate from those counts.

The [engine](../../../plugins/mobile-optimizer/scripts/mobopt/android/transfer.py)
already supplies a planned target per item for both Copy and Move.

- Ordinary images and videos use year/month under the chosen folder.
  [Date assignment](../../../plugins/mobile-optimizer/scripts/mobopt/android/offload.py)
  uses a date in the filename, then modification time. This can differ
  from the capture date used by a search. Other files use the chosen folder.
- A [professional archive template](../intelligent-assistant/issues/22-archive.md)
  preserves the source tree inside a separate session folder.
- An identical verified file may already exist under another name in a
  personal archive. A new copy may be unnecessary. A different file at
  the target must never be overwritten. The result needs the actual
  verified location, which can differ from the planned location.

## Compact review

Show the source, planned destination and effect on originals. Let the
button state the operation and count. Omit repeated titles, introductory
sentences and empty status rows. Use the same [review pattern](spec.md#a-common-review-for-every-change)
for direct actions, assistant requests, combined steps and resumed work.

### Copy one file

> **Da** Telefono personale · `DCIM/Camera/IMG_20261108.jpg`
>
> **A** Archivio foto · `/Volumes/Archivio/2026/11/`
>
> L’originale resta sul telefono.
>
> **Copia 1 file** · Modifica · Annulla

### Move several files

> **Da** Telefono personale · `DCIM/Camera/`
>
> **A** Archivio foto · `/Volumes/Archivio/` · 6 cartelle per anno e mese
>
> Gli originali saranno rimossi solo dopo la verifica di ogni copia, anche se già presente.
>
> **Sposta 128 file** · Modifica · Annulla

For a single item, show its name and planned folder directly. For several
items, show the common source or folder count and summarize the destination
folders. Make all source-to-target pairs available in Details. Keep the
phone name with the source and the destination alias with its path.
Disambiguate identical phone names when necessary.

Keep total size, sufficient free capacity, serial and technical details
available on demand. Surface estimated recovery for a storage goal and
make clear that copying frees no space in that context. Reuse existing
phone and folder icons alongside readable labels. Allow paths to wrap.
After confirmation, replace the review with [compact progress](transfer-performance.md#progress-and-timings).
Keep the search preference in Settings and phase durations in Activity.

## Folder organization

Never interrupt a transfer to ask how to organize files. Use the first
applicable choice in this order.

1. **Edit** in the review applies to this transfer only.
2. **Settings → Destinations** saves a [preference](../../../GLOSSARY.md#saved-preference)
   for the phone and mounted folder. Direct selection and all names for
   the same folder share it. Preserve existing choices. **Use default**
   removes the override.
3. **Settings → Transfers** sets the owner's default for all phones.
   Start with **Year and month**. The plugin and desktop share this setting.

| Choice | Planned path relative to the chosen folder |
| --- | --- |
| Year and month (default) | `2026/11/IMG_20261108.jpg` for photos and videos. Other files go directly into the chosen folder. |
| Keep original folders | `DCIM/Camera/IMG_20261108.jpg` preserves the source tree relative to the shared storage root. |
| All files in the chosen folder | `IMG_20261108.jpg` with no extra folders. |

Keep professional archive templates and customer isolation independent of
personal preferences. Only the shared engine calculates targets. Rebuild
the plan and check collisions whenever the layout, destination, selection
or operation changes. No approval carries over. Never overwrite a different
file. Apply the [duplicate search setting](transfer-performance.md) separately
from folder organization. Keep the existing safety requirements for
[copy](../mobile-optimizer-desktop/issues/12-verified-copy.md)
and [move](../mobile-optimizer-desktop/issues/13-verified-move.md).

## Conditional warnings

Show only relevant warnings and a short next step. Keep them above the
confirmation. For one uncertain candidate and incomplete coverage, the
two messages can coexist.

> 1 file escluso per data o tipo incerti. **Esamina**
>
> Scansione incompleta. Potrebbero esserci altri file. **Ripeti scansione**

- Keep deliberate exclusions separate from uncertainty. Count only items
  in this request, once each. Hide zero counts.
- For an explicit request for all files, follow the [existing scope rule](../structured-requests/issues/14-workspace.md).
  Offer a rescan or a deliberate choice of the verified subset before
  approval. Choosing that subset cannot start the transfer.
- Keep insufficient space, unavailable destinations, name conflicts and
  changed files visible. Count only eligible files in the action button.
  Never offer execution when no eligible files remain.

## Acceptance scenarios

| Case | Expected result |
| --- | --- |
| One ready photo with sufficient space | Show its source and planned year/month path. No serial, disk statistics, empty warning or extra folder prompt is needed. |
| A photo, a document and media from different months | Show a truthful summary. Details map each source to its own planned target. |
| Switch to a flat folder with two different files of the same name | Invalidate the previous review and expose the conflict before approval. Neither file overwrites the other. |
| One eligible file, one uncertain candidate and a partial scan | Distinguish the eligible count, excluded item and incomplete coverage. Offer inspection and rescan. |
| The same bytes exist under another name | With search off, use the planned target for Copy, Move and Offload. With search on, show the actual verified location when reusing an existing file. Always keep the phone original for Copy. |
| A move reuses a copy | Show the verified location and require fresh verification before removing the original. |
| Change phones, destinations or customer sessions | Never carry a personal layout into a different scope or reuse a previous approval. |

Check both languages, narrow panels and long paths. Update the [UI assertions](../../../desktop/tests/goals.test.tsx)
for serial placement and zero omissions while preserving identity, scope
and confirmation checks.
