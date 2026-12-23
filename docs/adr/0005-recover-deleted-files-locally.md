# Keep recoverable deletions on the computer

Use [local trash](../../GLOSSARY.md#local-trash) by default for selected
file deletions so the owner can reclaim phone space and still recover a
file. This keeps a personal copy on the computer or a chosen external
drive until recovery or expiry. Permanent deletion requires an explicit choice.

## Consequences

The plugin owns the recovery record and verifies each local copy before
removing the original. It must retain the association with the source
phone and original path so both interfaces can offer the same recovery
options. The history stays on the computer even when the trash volume
is disconnected. An unavailable volume cannot implicitly turn a recoverable
deletion into a permanent one. See [retention and recovery](../desktop.md#retention-and-recovery).

Restoring an approved item to its original location is a narrow exception
to the [current prohibition on writing files to the phone](../../CLAUDE.md#safety-invariants).
The implementation must explicitly flag this change in the PR title and
update the invariant and its tests together. The exception authorizes no
general upload capability. Browsing, previewing and planning stay read-only
on the phone.
