# Extend recoverable deletion to cleanup

A [cleanup group](../../GLOSSARY.md#cleanup-group) can contain the owner's
last copy of a sent photo. Apply the [local trash decision](0005-recover-deleted-files-locally.md)
to personal and potentially valuable files found during cleanup, even
when the owner starts with a whole group. The extra computer space and
verification time preserve a recovery path for those files.

## Consequences

The shared engine must support individual exclusions and show which files
will be recoverable. Regenerable caches and empty folders can be cleared
directly after confirmation. A group label alone cannot establish that
every item can be regenerated.

Keep the existing explicit permanent cleanup workflow available. Never
silently route a recoverable request to it when the trash volume is absent
or full. Both interfaces must distinguish the two outcomes before approval.
