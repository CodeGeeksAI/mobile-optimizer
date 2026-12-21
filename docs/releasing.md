# Release operations

Choose exactly one release label before merging a PR into `main`. Labels such
as `bug` and `documentation` can accompany it.

| Label | Result |
| --- | --- |
| `major_release` | Increment major and reset minor and patch |
| `minor_release` | Increment minor and reset patch |
| `patch_release` | Increment patch |
| `no_release` | Merge without publishing |

The release workflow bumps both host manifests, the desktop npm and Cargo
manifests and their lockfiles together. Tauri reads the version from Cargo.
Leave those versions to the workflow. It regenerates the Codex skills and
validates the archived plugin outside the checkout before atomically pushing
the release commit and its tag. A `no_release` merge skips these jobs and
never requests signing credentials.

## GitHub Actions

The **Release label** check reports missing or conflicting labels on the PR.
The release workflow verifies the labels at merge and fails if the choice is
invalid. The check is advisory for merging.

Only the tag and publication jobs request `contents: write`. The tag job
pushes directly to `main`. Configure a protected `macos-distribution`
environment for staging, restricted to trusted merges and required reviewers.
Store these as environment secrets and keep them out of source, logs and
artifacts.

| Secret | Purpose |
| --- | --- |
| `APPLE_CERTIFICATE`, `APPLE_CERTIFICATE_PASSWORD` | Base64 Developer ID Application PKCS#12 and its password for the ephemeral runner |
| `APPLE_SIGNING_IDENTITY` | Full Developer ID Application signing identity |
| `APPLE_API_KEY_P8` | Raw App Store Connect team API private key for notarization |
| `APPLE_API_KEY_ID`, `APPLE_API_ISSUER` | Key ID and issuer UUID for that key |

The staging job checks out the tag, [builds and tests the app](../desktop/DEVELOPMENT.md#build-and-smoke-test-the-macos-app)
and imports the certificate only after the smoke test. It signs the interpreter
and app with the hardened runtime and timestamp, submits a ZIP for
notarization, staples the accepted ticket to the app and makes the final ZIP.
Staging verifies both extracted downloads.

- `mobile-optimizer-plugin-VERSION.tar.gz` contains the dual-host plugin
  without the desktop tree. Both host manifests must match the tag, generated
  skills must be fresh and the CLI must start outside the checkout.
- `mobile-optimizer-macos-arm64-VERSION.zip` contains the Apple Silicon
  application. Its identifier, versions, Developer ID signatures, notarization
  ticket and Gatekeeper assessment must pass. Ad hoc builds fail this step.

Configure a separate protected `release-acceptance` environment for
publication. Require human reviewers, disable self-approval and keep Apple
credentials exclusively in `macos-distribution`. Configure both environments
before enabling releases. Declaring a name in YAML alone provides no review
gate. Reviewers must download the staged artifact from the workflow run,
verify the exact tag and builds and complete the
[release acceptance checks](features/mobile-optimizer-desktop/issues/31-release-acceptance.md)
before approving publication. Reject the deployment if evidence is missing.
A rebuilt candidate requires a new review.

The publication job verifies the checked-out revision and file hashes against
the staging job. It uploads the pair to one draft, compares the names and
[GitHub asset digests](https://docs.github.com/en/rest/releases/assets)
with the staged pair and only then makes the release public. The workflow
artifact expires after seven days. The two downloads remain separately
installable on the release.

## Isolated verification

Run the following at the repository root.

```sh
uv run plugins/mobile-optimizer/tests/run_tests.py -k release_pipeline
```

These scenarios use temporary Git repositories, actual plugin archives and
simulated Apple tools and release uploads. They exercise version and signature
failures, missing artifacts, an interrupted upload and a retry. Complete the
[hardware acceptance checks](features/mobile-optimizer-desktop/issues/31-release-acceptance.md)
before approving distribution.

## Recovery

- After editing labels, wait for the **Release label** check to finish again.
- Rerun failed jobs after correcting a failed build or signing setup. If the
  commit and tag exist, the workflow uses that version for the same PR.
  For an interrupted upload, retry publication with the same staged files.
  The workflow reuses the draft and replaces its two assets. It refuses to
  alter a published release with different digests.
- If the staging artifact has expired before publication, rerun staging and
  publication from the original tag. Never substitute a local ad hoc build.
- If several release PRs merge close together, each requests a separate bump.
  Release snapshots follow the tip of `main` at processing time, so a snapshot
  can include changes from a later PR that already merged.
