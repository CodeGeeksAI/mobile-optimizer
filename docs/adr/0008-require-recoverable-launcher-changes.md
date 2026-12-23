# Require recoverable launcher changes

Launchers differ in how they expose app groups, folders and positions.
Support an editable [app organization plan](../../GLOSSARY.md#app-organization-plan)
and manual guidance independently of automatic changes. Offer automatic
changes only for a launcher version and view where Mobile Optimizer can
capture the original layout, verify each change and restore the layout.

## Consequences

The assistant can interpret requests, classify apps and propose a layout.
Only the shared local engine validates the plan, executes approved moves,
checks their effects and restores a previous layout. Never execute ADB
commands supplied by a model.

Detect the active launcher and check support separately for the app drawer
and Home screen. If existing folders are observable, preserve them by
default. The owner can request a fresh arrangement and lock individual
apps or folders. A saved proposal cannot substitute for a
[layout snapshot](../../GLOSSARY.md#layout-snapshot) taken on the phone
before applying changes. Keep the snapshot on the computer.

Where a launcher offers no suitable interface, investigate controlled
ADB gestures separately to avoid installing software on the phone.
The [current ban on input events](../../CLAUDE.md#safety-invariants)
remains in force. Any exception requires an explicit review of that rule
and its tests. It must require owner approval for the specific plan and
stop immediately on an unexpected state.
