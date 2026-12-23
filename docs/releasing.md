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
still runs CI on the push to main.

## Untagged CI builds

[CI](../.github/workflows/ci.yml) runs on pull requests, pushes to main and manual dispatch. The desktop job requires lint, workflow checks, both Python versions and plugin validation. After the native tests and smoke test, it packages the exact checkout. The artifact name contains the tested SHA, run number and attempt. It expires after 14 days. PR builds can refer to a temporary merge SHA. Manifest versions stay unchanged. These downloads are for testing and require GitHub access. A release always rebuilds from its tag.

## Public distribution

The [release workflow](../.github/workflows/release.yml) prepares both downloads together. No Apple account, Developer ID, notarization or signing secret is used. The existing optional signing script is outside the distribution path. The local ad hoc signature checks integrity but does not identify a developer to Gatekeeper. Include the [first-launch instructions](desktop/user-guide.md) in release notes.

Before merging, configure **release-acceptance** in GitHub with required reviewers and prevent self-review. An environment name in YAML alone does not enforce approval. Publication also requires an approved review for that environment in the [run history](https://docs.github.com/en/rest/actions/workflow-runs#get-the-review-history-for-a-workflow-run). Limit writes to the version/tag job and publication job. A merge can already affect plugin marketplace users tracking main.

The tag job starts from the tip of main and checks that the PR merge is an ancestor. Avoid overlapping release merges. Check the tagged SHA and the actual version diff before approval. The tagged job runs both test suites, builds a fresh app on macOS and checks the extracted archives. Failure of either package stops both downloads. The staging artifact expires after 14 days.

| Asset | Verification |
| --- | --- |
| `mobile-optimizer-plugin.tar.gz` | Both manifests match the tag. Run validation and CLI help outside the checkout. The desktop build tree is excluded. |
| `Mobile-Optimizer-macOS-arm64.zip` | Check app identity, both bundle versions and the ad hoc signatures of the app and interpreter after extraction. |
| `SHA256SUMS` | SHA-256 of both archives, using stable names. Run `shasum -a 256 -c SHA256SUMS` beside both downloads. |

Download the artifact from that run, verify the checksums and complete the [release checklist](desktop/release-1.0.md) before approving publication. The release job matches the tag commit and all three hashes with the staging receipt. It uploads to a draft, compares GitHub asset names and digests, then publishes. Each tagged release keeps its own files. The [latest ZIP](https://github.com/CodeGeeksAI/mobile-optimizer/releases/latest/download/Mobile-Optimizer-macOS-arm64.zip) and [checksums](https://github.com/CodeGeeksAI/mobile-optimizer/releases/latest/download/SHA256SUMS) become available after the first desktop release.

## Local verification and recovery

Run `uv run plugins/mobile-optimizer/tests/run_tests.py -k release_pipeline`. Tests use real Git archives, simulated platform tools and a fake GitHub release. Use `make desktop-package` for the actual Mac ZIP. Local packaging writes a checksum for that ZIP alone.

On failure, correct the cause and rerun the failed jobs. A retry reuses the release commit and tag for the PR. A partial upload reuses its draft. Different digests on a published release stop the workflow. If staging expires or changes, rebuild from the original tag and repeat acceptance. Never substitute a different local build.
