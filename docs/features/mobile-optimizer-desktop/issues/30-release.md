# 30. Stage matching plugin and macOS artifacts

**Status:** done

[Specification](../spec.md) · [User stories 45, 46](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

A maintainer can stage the standalone plugin and desktop installer from a single
release version without publishing incomplete artifacts.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

Version propagation and retry behavior span tagged sources, generated host packages
and platform-specific builds.

## Acceptance criteria

- [x] Extend the current release-label workflow to derive the desktop and both plugin
      versions from the same tag. Preserve no-release behavior and generated skill
      validation.
- [x] Stage separately installable plugin and macOS artifacts from that revision for the
      same GitHub Release. Validate the archived plugin outside the checkout and verify
      the installer version and signing status.
- [x] Refuse mismatched, missing or failed artifacts. Allow a retry against the same tag
      without creating a second version. Exercise the publication step against a fake
      release target and verify a single release contains both downloads. Keep staging
      separate from publication.
- [x] Extend the existing isolated release scenarios for success, a failed Mac build,
      version mismatch, retry and no-release. Do not publish a real release as part of
      this ticket.

## Blocked by

- [29 Install a self-contained macOS build](29-mac-installer.md)

## Verification

The isolated release tests used a fake target. The distribution check
rejected a real ad hoc development build. The packaging implementation
from [ticket 29](29-mac-installer.md) was available for these tests.
Real installation and acceptance still block public distribution.
Configure the [required reviewers](../../../releasing.md#github-actions)
before releasing.
