# Mobile Optimizer

Mobile Optimizer assesses an Android device from a computer and helps its owner
review and approve changes to the device.

## Language

### App security scan

A read-only assessment of the apps installed in the phone's personal profile.
It inventories the apps and checks the accessible APKs, including split APKs.

### App security report

The result of an **App security scan**. It identifies the installed apps,
records findings and coverage gaps, and gives the evidence for each
**Removal recommendation**.

### Removal recommendation

A proposal to uninstall a specific app version, backed by evidence tied to
that app and an account of what uninstalling it would remove. It requires the
owner's explicit approval before removal.

### Disruptive ad

An ad that interferes with normal device use, such as a popup on the home
screen or an ad that impersonates a system alert.

### Guided ad check

An owner-initiated check while a recurring **Disruptive ad** is visible. It
identifies the app when the available evidence is conclusive and marks the ad
as unattributed otherwise.

### Ad filtering

An optional, reversible device setting that blocks requests to advertising
domains.

### Connection check

A read-only check that establishes whether the computer can detect a phone
and whether the phone is ready. A missing phone alone does not establish
why the connection failed.

### Ready phone

A phone that has authorized this computer and responds to requests for
device information. A phone awaiting authorization is detectable but
not ready.

### File category

A way to identify files by kind, origin or purpose. A screenshot in a
WhatsApp folder can match both categories and still counts as one file.

### Search results

The files that match the current filters within the **Media search scope**.
The owner can browse them without choosing any files.

### File selection

The files the owner has marked, directly or through an assistant. A selection
can exist without an intended operation and grants no permission to change
the phone.

### File operation plan

A preview of one operation on an exact **File selection** for one phone,
including its destination when applicable. Approval applies only to the
reviewed plan.

### Local trash

A collection of recoverable files kept on the owner's computer or a
chosen external drive. Moving a file to local trash removes the original
from the phone only after verification of the stored copy.

### Trash retention period

The time a file stays in **Local trash** before it is eligible for permanent
removal. The owner can also choose to empty **Local trash** manually.

### Restore to phone

Recovery of a file from **Local trash** to its original location on the
phone it came from. The owner can instead recover a copy to a folder on
the computer.

### Saved preference

A choice the owner explicitly asks Mobile Optimizer to remember on their
computer, such as a preferred destination. A preference can prefill a
**File operation plan** but cannot approve it.

### Media search scope

The media collections included in a search on the selected phone. The
owner can narrow this scope by source. An inaccessible collection leaves
a gap in the results.

### Capture date

The date a photo or video was originally taken. The date a file was last
modified can differ from its capture date.

### Phone profile

The local record for one phone, including its display name, saved preferences,
past reports and activity. Renaming a phone leaves its identity and history
unchanged.

### Temporary conversation

A conversation the owner can use during the current session without adding
it to the local conversation history of the **Phone profile**. Actions the
owner confirms still appear in the activity history.

### Active phone

The phone the owner is currently working with. Its **File selection**,
conversation, history, saved preferences and **Local trash** are
separate from those of every other phone.

### Local suggestion

A review option based on measurements of the **Active phone** without
asking an AI service. It leads to the relevant findings or **Search results**
and grants no approval to act.

### Cleanup group

A set of items on the **Active phone** that the owner can review together
for a common reason, such as copies of sent media. Membership alone says
nothing about whether another copy exists or whether removal is approved.

### App reset

Removal of an installed app's local accounts, settings and offline content
while keeping the app installed. Clearing temporary cache files alone
does not reset the app.

### App drawer

The launcher's view of apps available to open. On phones with a separate
app drawer, an app can appear there without a shortcut on the **Home screen**.

### Home screen

The launcher's pages of shortcuts, folders and widgets. Some launchers
show all apps here instead of providing a separate **App drawer**.

### App group

A set of apps that belong together according to the owner's criteria,
such as apps for travel. A group can be useful even when the launcher
cannot represent it as a folder.

### App organization plan

An editable proposal for arranging apps and **App groups** in the
**App drawer** or on the **Home screen** of the **Active phone**.
Approving a change to one view leaves the other outside that approval.

### Locked placement

An app or folder the owner has chosen to keep in place when revising an
**App organization plan**. A **Saved preference** for grouping an app
can guide future proposals without locking its position.

### Saved app organization

The arrangement the owner saved for one view of the **Active phone**.
It serves as a reference for proposing where newly installed apps belong.

### Layout snapshot

A record of the actual arrangement of a launcher view on one phone before
a change. Restoring it returns that view to its previous arrangement.

### Health check

A read-only assessment of the **Active phone** covering battery condition,
temperature, free space, time since restart and update age. A battery's
reported condition is distinct from its current charge level.

### Performance sample

A measurement of the **Active phone** over a short interval. A sample can
show high resource use without establishing the cause of a slowdown.

### Phone analysis

A read-only review of storage, cleanup opportunities, apps, health and
performance on the **Active phone**. Its report brings together findings,
gaps and **Local suggestions** for the owner to explore.

### Diagnostic history

The dated results of in-depth checks and before-and-after comparisons
kept for one **Phone profile**. An earlier reading describes the phone
at the time of measurement.

### Restore app access

Making a previously removed preinstalled app available again to the
original Android user. Restoring access does not recover the owner's
deleted app data.

### Optimization plan

The owner's choice of actions toward one goal for the **Active phone**,
with overlapping items counted once and any shortfall shown. Each action
that requires approval keeps its own review, including any **File operation plan**.

### Folder organization

The rule that determines where each file belongs inside the destination
of a copy or move. It can group photos and videos by year and month,
preserve original folders or place all files directly in the chosen folder.

### Recursive duplicate search

An optional search for an identical copy elsewhere under the destination
folder, including files with a different name. The file at the planned
path is always checked independently.
