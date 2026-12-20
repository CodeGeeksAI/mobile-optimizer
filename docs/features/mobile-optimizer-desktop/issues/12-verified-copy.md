# 12. Copy the exact selection to a chosen destination

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 18, 19, 20, 22](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can choose files and copy them to a Mac folder, external drive or mounted
NAS while keeping originals on the phone.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Exact plan binding and destination integrity are the foundation for every later
operation that can remove data.

## Acceptance criteria

- [ ] Build the plan in the plugin from the exact selected identities. Bind it to phone,
      source evidence, copy mode and destination. Concurrent previews for the same phone
      must remain independent even within one second.
- [ ] Offer a native chooser and explicit per-profile preference to remember, change or
      forget a destination. Show the real target, file count, bytes and the fact that
      copying frees no phone space.
- [ ] Preview without changes. Require confirmation and revalidate the plan and
      destination. Reject changed mode or device and report missing or changed files
      without reading replacements as approved originals.
- [ ] Verify new and existing content with SHA-256, preserve year/month media
      organization, reuse an identical copy under a different name and never overwrite a
      different file.
- [ ] Check two simultaneous plans, a renamed match, a same-size mismatch, a full disk
      and a missing NAS. Show per-file progress, recorded outcomes and zero original
      removals.

## Blocked by

- [03 Switch and name isolated phone profiles](03-phone-profiles.md)
- [08 Mark files without starting an operation](08-selection.md)
