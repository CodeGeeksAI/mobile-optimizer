# Release operations

Choose exactly one release label before merging a PR into `main`. Labels such
as `bug` and `documentation` can accompany it.

| Label | Result |
| --- | --- |
| `major_release` | Increment major and reset minor and patch |
| `minor_release` | Increment minor and reset patch |
| `patch_release` | Increment patch |
| `no_release` | Merge without publishing |

The release workflow updates both host manifests and regenerates Codex skills.
It validates an archive of the new tag, pushes the release commit and tag
together, and publishes the GitHub Release with a tarball from that tag. The
marketplace entries resolve the plugin directory, which supplies the version
through its host manifest.

## GitHub Actions

The **Release label** check reports missing or conflicting labels on the PR.
The release workflow verifies the labels at merge and fails if the choice is
invalid. The check is advisory for merging.

As in llm-wiki, release jobs use the built-in `GITHUB_TOKEN` with
`contents: write`. The release job pushes the version commit directly to
`main` and creates the tag. A separate job publishes the GitHub Release.

## Recovery

- After editing labels, wait for the **Release label** check to finish again.
- If release preparation or publication fails, rerun the Release workflow.
  If a tag and commit were already pushed, the workflow uses that version
  for the same PR.
- If several release PRs merge close together, each requests a separate bump.
  Release snapshots follow the tip of `main` at processing time, so a snapshot
  can include changes from a later PR that already merged.
