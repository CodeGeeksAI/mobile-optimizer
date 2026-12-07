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

## GitHub setup

- Require a pull request and the GitHub Actions **Release label** status check
  on `main`. Give the dedicated release App an always-allow bypass for these
  two requirements. Use a separate ruleset for the prohibition on deleting or
  force-pushing `main`.
- Install the private CodeGeeksAI release App on this repository alone, with
  repository contents write permission. Set `RELEASE_APP_CLIENT_ID` as a
  variable and `RELEASE_APP_PRIVATE_KEY` as a secret in the `release`
  environment, with deployment restricted to `main`. The App pushes the release
  commit and tag. GitHub Actions publishes the release with its job token.

## Recovery

- After editing labels, wait for the **Release label** check to finish again.
- If release preparation or publication fails, rerun the Release workflow.
  If a tag and commit were already pushed, the workflow uses that version
  for the same PR.
- If several release PRs merge close together, each requests a separate bump.
  Release snapshots follow the tip of `main` at processing time, so a snapshot
  can include changes from a later PR that already merged.
