# Mobile Optimizer 1.0 release checklist

**Status — in preparation.** The current local build still reports 0.4.0. Its desktop changes did not ship with the original v0.4.0 tag. No RC tag is needed. The merge label for the first stable release from 0.4.0 is `major_release`.

## Local evidence before the merge

- [x] Run plugin tests, manifest and generated skill checks.
- [x] Run UI and Rust tests, including manual updates and retry.
- [x] Build the self-contained arm64 app in an isolated tree with fresh npm and Cargo output. Verify the pinned Python archive, relocated launch with simulated ADB, extracted ad hoc signatures, version and ZIP checksum.
- [x] Compare the bundled engine and checkout with simulated ADB.
- [x] Capture the real interface in Italian and English, including dark mode. Review the [user](user-guide.md) and [developer](../../desktop/README.md) guides and their Italian editions.

### Rehearsal on 2026-12-23

A disposable Git repository with no remote produced both untagged archives and a simulated v1.0.0 pair after a major bump. Both SHA-256 checks passed, as did the relocated startup test and engine parity check. The original checkout kept version 0.4.0. Local checks passed 1,358 plugin tests, 340 UI tests and 40 native tests. Three review tests failed in the first concurrent UI run and passed in the full isolated run. The two Astro drafts each served six screenshots and one cover. Production output excluded both article routes.

The GitHub repository had no deployment environments when checked. Configure the approval gate before merging. The latest public release at this check was plugin-only v0.4.0.

## Before merging

- [ ] Verify the PR checks and record the actual tested SHA, run number and candidate checksums. Download and exercise that CI artifact. Check that the release label is unique.
- [ ] Configure the GitHub environment `release-acceptance` with required reviewers and prevent self-approval. Verify this before merging. Confirm the workflow can push the version commit and tag.
- [ ] Review the [original acceptance scenarios](../features/mobile-optimizer-desktop/issues/31-release-acceptance.md) and [maintenance evidence](../features/desktop-maintenance/issues/31-live-acceptance.md). Record failures, skipped cases and owners. Keep provider tests subject to separate explicit permission and cost approval.
- [ ] Review both Code Geeks drafts and the localized screenshots. Leave the drafts unpublished.

## Before approving the tagged release

- [ ] Record the tag, commit, run, artifact ID, SHA-256 values, device and OS versions without serial numbers. Test the actual staged files again, even if the PR artifact passed.
- [ ] Check the archive and install from Finder on a clean Apple Silicon Mac without Python or developer tools. Record the actual Gatekeeper warning, guided first launch and the outcomes of declining and accepting ADB setup.
- [ ] Check USB connection, language, theme, folder scope, previews, selection, cleanup, protected apps, diagnostics and the history of the same phone.
- [ ] With disposable files only, test copy, move, conflicts, duplicates on and off, USB and NAS interruption, resume, computer trash and both recovery destinations. Verify hashes and retained originals. Never empty personal trash.
- [ ] Check parity with both plugin hosts on the same permitted data. Verify local-only operation and disconnected profiles. Keep untested features visible in the acceptance record.
- [ ] Check manual updates with no network and an available stable release. Verify release notes and the exact ZIP destination. No automatic installation.
- [ ] Approve the paired publication only when all required results are recorded. Review a new artifact again after a rebuild.

## After publication

- [ ] Download all three public assets. Check both digests and the latest-release URLs against the tagged files.
- [ ] Verify the user guide links and both blog previews. Set the real publication date before publishing the two translations together.
