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

A review option derived from measurements on the **Active phone** without
asking an AI service. Opening it shows the matching **Search results**.
