# Use a dedicated GitHub App to write release commits

GitHub requires the release label check on `main`, and plugin marketplaces
read the manifest version from that branch. A private GitHub App installed only
on this repository can publish the post-merge commit and tag together while
maintainers continue to merge through pull requests. CodeGeeksAI disables
deploy keys, and the App keeps release authentication independent of any
maintainer account.

See [release operations](../releasing.md) for setup and recovery.
