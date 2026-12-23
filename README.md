# mobile-optimizer

![Android phone connected by USB to a computer showing storage usage](docs/assets/mobile-optimizer.jpg)

A plugin for [Claude Code](https://claude.com/claude-code) and Codex that analyzes and optimizes a phone from your computer. You plug the phone in, ask in your own language, and the agent measures, explains, and changes only what you approve.

Android is supported today. Nothing is installed on the phone.

> Leggi questa guida in italiano: [LEGGIMI.md](LEGGIMI.md).

[Mac user guide](docs/desktop/user-guide.md) · [Desktop development](desktop/README.md) · [Design and local vs. AI operations](docs/desktop.md)

## Install on Mac (Apple Silicon)

Download `Mobile-Optimizer-macOS-arm64.zip` and `SHA256SUMS` from the
[official release](https://github.com/CodeGeeksAI/mobile-optimizer/releases/latest).
[Verify the ZIP checksum](docs/desktop/user-guide.md#install-the-app), unzip it,
drag **Mobile Optimizer** to **Applications** and open it from Finder.

> [!WARNING]
> **First launch on macOS**
>
> Mobile Optimizer is signed ad hoc and is not notarized by Apple. If macOS says
> Apple could not verify that the app is free of malware, continue only if you
> trust the source and the ZIP checksum matches.
>
> 1. Click **Done** to keep the app. **Move to Trash** removes it.
> 2. Open **System Settings → Privacy & Security** and scroll down to **Security**.
> 3. Next to **Mobile Optimizer**, click **Open Anyway** if available.
> 4. Authenticate if prompted and confirm with **Open**.
>
> **Stop** if macOS reports that the app is damaged or contains malware.
> [Apple’s guide to opening apps safely](https://support.apple.com/en-us/102445)

Connect your Android phone with a USB data cable. Python is included. If ADB
is missing, review the download and license before choosing to install it.
Follow the USB debugging and authorization prompts. Local browsing works
without an AI account.

## Contents

- [What it does](#what-it-does)
- [Why not a cleaner app from the store](#why-not-a-cleaner-app-from-the-store)
- [What it cannot do](#what-it-cannot-do)
- [What adb is](#what-adb-is)
- [Requirements](#requirements)
- [Step 1: install adb on the computer](#step-1-install-adb-on-the-computer)
- [Step 2: turn on Developer options on the phone](#step-2-turn-on-developer-options-on-the-phone)
- [Step 3: turn on USB debugging](#step-3-turn-on-usb-debugging)
- [Step 4: connect and authorize the computer](#step-4-connect-and-authorize-the-computer)
- [Step 5: install the plugin](#step-5-install-the-plugin)
- [Commands](#commands)
  - [Security commands](#mobile-security)
- [How changes are kept safe](#how-changes-are-kept-safe)
- [Where reports are stored](#where-reports-are-stored)
- [Use it without an agent](#use-it-without-an-agent)
- [Troubleshooting](#troubleshooting)
- [Tested on](#tested-on)
- [Development](#development)
- [License](#license)

## What it does

| Command | What you get | Changes the phone |
| --- | --- | --- |
| `/mobile-doctor` | Checks adb, the cable connection and the authorization | no |
| `/mobile-storage` | Where the space went: totals, space by kind, heaviest folders, largest files | no |
| `/mobile-files` | Browse, copy, move or delete selected files | confirmed moves or deletions |
| `/mobile-cleanup` | Junk that can be deleted, by group: app caches, temporary files, installers, sent-media copies, empty folders | only the groups you approve |
| `/mobile-performance` | Memory and CPU, top 5 apps for each, then cache trim, background cleanup, shorter animations, app recompilation | only the actions you approve |
| `/mobile-apps` | Apps by size and last use, preinstalled apps that can be removed, uninstall and data reset | only the apps you approve |
| `/mobile-offload` | Moves photos and videos to a folder on the computer or NAS, in `year/month`, verifying every copy before deleting it from the phone | only after a verified copy exists |
| `/mobile-health` | Signs of tampering, missing security updates, risky settings, battery wear | no |
| `/mobile-security` | Local APK scan, guided popup check, evidence-based removal and optional DNS ad filtering | only separately approved removals and DNS changes |

The plugin is written in English, and the agent answers in the language you write in.

## Why not a cleaner app from the store

Cleaner and booster apps run *inside* the phone, as ordinary apps, so Android limits what they may do. This plugin runs *outside* it, through the debugging interface Android provides for exactly this kind of work. The differences below are properties of the two approaches that you can check, not opinions.

| | Cleaner app from the store | mobile-optimizer |
| --- | --- | --- |
| Installed on the phone | Yes, and it uses storage, memory and battery itself | Nothing is installed on the phone |
| Ads, tracking, account | Common in free apps; paid tiers remove ads | No ads, tracking or account. The optional DNS filter uses the resolver you choose |
| Permissions you grant | Often "all files access", usage access, accessibility, notifications | One: USB debugging for your own computer, which you can turn off afterwards |
| Other apps' caches | Since Android 6 an app cannot clear another app's cache; it can only send you to Settings | Clears all app caches with Android's own `pm trim-caches` |
| Files under `Android/data` | Out of reach for apps since Android 11 | Listed and measured |
| Preinstalled apps | Cannot be removed by an app | Removed from your profile, with the command that brings each one back |
| "RAM boost" | Kills processes that Android often restarts at once, sometimes on a timer | Closes cached apps once, when you ask, and shows memory before and after |
| Photos and videos | Suggests deleting "similar" or "large" items | Moves them to your disk and deletes a file only after an identical SHA-256 copy exists |
| Before deleting | A total, and a button | The exact list, saved as a plan; only that plan can be applied |
| Afterwards | Usually nothing | A journal of every change, with the undo command where one exists |
| Explanations | Fixed screens | An agent that reads the numbers with you, in your language |
| Source code | Closed | Open, MIT license |

One more difference: this plugin has nothing to sell you after the scan, so it has no reason to make the phone look worse than it is. When nothing needs cleaning, it says so.

## What it cannot do

- **Live readings need a computer and a cable.** The CLI and local desktop controls work without an AI account. The plugin needs Codex or Claude Code.
- **No root.** System partitions and the private data of other apps (`/data/data`) are out of reach. So are the Secure Folder and work profiles.
- **Grouped cleanup and clearing app data are permanent.** Trash applies to selected files in `/mobile-files`.
- **Antivirus coverage.** `/mobile-health` reports device indicators. `/mobile-security scan` checks accessible installed APKs with separately installed ClamAV signatures.
- **No miracle speed-ups.** A phone that is slow because its storage is nearly full, or because one app misbehaves, can be helped. A phone that is slow because its hardware is old cannot. The plugin reports measured numbers and promises no percentage.
- **Android only, for now.** iOS exposes far less to a computer; support is not written yet.
- **Brand-specific suggestions exist for Samsung only.** Every other brand gets the generic Android features, which are most of them.

## What adb is

adb, the Android Debug Bridge, is Google's official command line tool for talking to an Android device from a computer. It is part of the Android developer kit, in a package called "SDK Platform-Tools". Developers use it every day to install and inspect apps; Android Studio uses it under the hood.

Three facts matter here:

- **It is opt-in.** adb talks only to a phone on which you turned on *USB debugging*, an option hidden behind the *Developer options* menu.
- **It is per computer.** The first time you connect, the phone shows the fingerprint of the computer's key and asks whether to trust it. No approval, no access.
- **It is not root.** Through adb the computer acts as the `shell` user: more than an app can do (list all files in shared storage, ask the package manager to remove an app, read system statistics), far less than the system itself.

This plugin sends adb commands on your behalf. Without adb installed on the computer it cannot do anything.

## Requirements

| Where | What |
| --- | --- |
| Computer | macOS, Linux or Windows |
| Computer | adb (Android SDK Platform-Tools): see step 1 |
| Computer | Python 3.10 or later; no extra packages |
| Computer | Claude Code or Codex |
| Phone | Android with USB debugging on: see steps 2 to 4 |
| Between them | A USB cable that carries data; many cheap cables only charge |

## Step 1: install adb on the computer

If ADB is missing on macOS, use the app’s setup guide or ask
`/mobile-doctor` to preview `setup adb`. Check the destination and read
[Google’s terms](https://developer.android.com/studio/terms). Only after
explicit consent, `setup adb --confirm` downloads and verifies Platform-Tools
for Mobile Optimizer. Your shell’s `PATH` stays unchanged. Run `doctor` to
check the result.

**macOS** (with [Homebrew](https://brew.sh)):

```bash
brew install --cask android-platform-tools
```

**Debian, Ubuntu:**

```bash
sudo apt install adb
```

**Fedora:**

```bash
sudo dnf install android-tools
```

**Arch:**

```bash
sudo pacman -S android-tools
```

**Windows** (PowerShell):

```powershell
winget install Google.PlatformTools
```

**Any system, by hand:** download "SDK Platform-Tools" from <https://developer.android.com/tools/releases/platform-tools>, unzip it, and add the folder to your `PATH`.

If you used guided setup, use `/mobile-doctor` for this and subsequent
ADB checks. For an installation on your shell’s `PATH`, run these commands.

```bash
adb version
python3 --version
```

The first prints `Android Debug Bridge version ...`; the second must print 3.10 or later. On Windows the Python command may be `python` or `py -3`.

## Step 2: turn on Developer options on the phone

Developer options is a settings menu that Android hides until you ask for it.

1. Open **Settings** and go to **About phone**.
2. Find **Build number**:
   - Samsung: **About phone > Software information > Build number**
   - Google Pixel, Motorola: **About phone > Build number**
   - Xiaomi, Redmi, POCO: **About phone > OS version** (older phones: **MIUI version**)
   - OnePlus, OPPO, realme: **About device > Version > Build number**
3. Tap it **seven times** in a row. The phone counts down ("You are 3 steps away from being a developer"), asks for your PIN, and confirms with **Developer mode has been turned on**.

## Step 3: turn on USB debugging

1. Open **Developer options**. It is a new entry at the bottom of **Settings** (Samsung), under **Settings > System** (Pixel), or under **Settings > Additional settings** (Xiaomi).
2. Scroll to **USB debugging**, turn it on, and accept the warning.

Two brand-specific obstacles:

- **Samsung, One UI 6 and later:** when *Auto Blocker* is on, USB debugging is greyed out. Turn it off in **Settings > Security and privacy > Auto Blocker**, then come back.
- **Xiaomi, Redmi, POCO:** also turn on **USB debugging (Security settings)** in the same menu. Without it the phone refuses changes to settings and app removal.

## Step 4: connect and authorize the computer

1. Plug the phone into the computer and **unlock the screen**.
2. The phone shows **Allow USB debugging?** with the fingerprint of the computer's key.
3. Tick **Always allow from this computer** and tap **Allow**.
4. On the computer, run:

   ```bash
   adb devices
   ```

   You should see one line with a serial number followed by `device`:

   ```text
   List of devices attached
   R58N12ABCDE    device
   ```

If the second column says `unauthorized`, the prompt on the phone was not accepted yet. If the list is empty, see [Troubleshooting](#troubleshooting). `/mobile-doctor` runs these checks for you and tells you which step is missing.

**When you are done,** turn USB debugging off again unless you use it regularly: it gives a trusted computer broad control of the phone.

## Step 5: install the plugin

**Claude Code** (inside a session):

```text
/plugin marketplace add CodeGeeksAI/mobile-optimizer
/plugin install mobile-optimizer@codegeeks-mobile-optimizer
```

**Codex:**

```bash
codex plugin marketplace add CodeGeeksAI/mobile-optimizer
codex plugin add mobile-optimizer@codegeeks-mobile-optimizer
```

Start a new session after installing. In Claude Code the commands appear as `/mobile-doctor` and so on (or with the plugin prefix, `/mobile-optimizer:mobile-doctor`, when another plugin uses the same name). In Codex they are skills: `$mobile-doctor`.

### Update the plugin

For an installation from the GitHub marketplace above, run these commands
from a terminal.

#### Claude Code

```bash
claude plugin marketplace update codegeeks-mobile-optimizer
claude plugin update mobile-optimizer@codegeeks-mobile-optimizer
claude plugin list
```

#### Codex

```bash
codex plugin marketplace upgrade codegeeks-mobile-optimizer
codex plugin add mobile-optimizer@codegeeks-mobile-optimizer
codex plugin list --marketplace codegeeks-mobile-optimizer --json
```

Check the installed version against the [latest GitHub release](https://github.com/CodeGeeksAI/mobile-optimizer/releases/latest),
then start a new Claude Code or Codex session to load the updated plugin.

## Commands

You can type a command, or simply say what you want: "why is my phone full?", "move my old videos to the NAS". The examples below show the command, a sentence that triggers the same work, and what comes back. The figures are illustrative.

### `/mobile-doctor`

Run this first. It checks that adb is installed, that the phone is attached and authorized, and prints the model, Android version, security patch level, battery and free space. When something is missing it names the step.

```text
/mobile-doctor
```

> "Is my phone connected correctly?"

| Item | Value |
| --- | --- |
| Manufacturer | samsung |
| Model | SM-G998B |
| Android version | 15 |
| Security patch | 2026-10-01 |
| Battery | 85% |

The desktop Overview and the plugin use the same local check. It requires no AI
account. A report can succeed while the phone still needs authorization. For
automation, run `--json doctor` and check that `data.status` is `ready` before
using `data.phone`. Choose a device with `--serial` if several are attached.
When none appears, try a data cable and check USB debugging. Only accept the
authorization prompt on a computer you trust.

Choose **Analyze phone** in Overview for a full local check. The CLI
equivalent is `analyze`. Storage, cleanup, apps, health and performance
contribute to one report. You can switch sections while checks run.
After a stop or a failed check, review the completed readings and any
gaps before deciding what to do. The engine highlights up to three
priorities first. Open a finding to inspect its evidence or expand the
list for more. Opening a result makes no change.

Expand the phone details in Overview to see the manufacturer, Android API
level, patch date and ADB version when available.

Use `profiles` to see saved phones even when disconnected. To assign a local
name, ask the agent to preview `--serial SERIAL profiles --name "Work phone"`
and confirm the device. Two profiles can have the same name.

### `/mobile-storage`

Storage starts with all shared files (`/sdcard/`) and the 20 largest files.
Choose a folder to update file counts, sizes and rankings automatically.
For a custom path or a different limit, choose **Refresh**. The capacity
ring and Android estimates cover the entire device. Expand **Entire device**
to see them when viewing a single folder. The CLI equivalent for eight files
from the camera folder is `storage --root /sdcard/DCIM/Camera/ --top 8`.

The read-only report shows totals, Android’s cached categories, scan coverage, files by type, heaviest folders and largest files.

```text
/mobile-storage
/mobile-storage 50
```

> "Show me the 50 largest files on the phone." · "How much space do videos take?"

| Type | Files | Size |
| --- | ---: | ---: |
| Videos | 1,127 | 48.0 GB |
| Images | 18,420 | 21.4 GB |
| Audio | 310 | 0.8 GB |

| File | Type | Modified | Size |
| --- | --- | --- | ---: |
| /sdcard/DCIM/Camera/20240815_101500.mp4 | Videos | 2024-08-15 | 3.9 GB |
| /sdcard/DCIM/Camera/20230710_183000.mp4 | Videos | 2023-07-10 | 2.7 GB |

Check the measurement time. Android categories may be older than the file
scan. Missing values remain unknown and partial totals cover only readable
items.

In Overview, choose **Find files to review**. The app measures screenshots
and videos of at least 100 MiB locally. Select a suggestion to see its
matching files. These figures describe occupied space. Opening a group
leaves the selection unchanged and uses no AI. The plugin offers the
same measurements with `storage --suggestions`.

The desktop saves dated measurements under `storage-reports/` in the
local data folder. Reports can include personal filenames. With the phone
disconnected, select its profile and open Storage to read the last report.
Check its date and coverage. Reconnect that phone for a current value.

### Serving several customers on one Mac

Choose **Settings → Start customer session** before connecting a customer’s
phone. Operator mode has its own professional destination names. Register
only shared archive roots there. If USB disconnects, reconnect the original
phone and choose to resume or end the session.

In **Professional destinations**, use a folder pattern such as
`{date}_{device}_{session}`. Review the proposed folder and edit the
device label if needed. Confirmation creates a separate folder that
preserves the source hierarchy. A new collision requires another review.

To reuse a request across customers, open **Professional shortcuts** in
**Settings** or **Temporary chat**. Choose a neutral label and enter a
standalone request such as “Show the 5 largest videos”. Review it and
choose **Save for all customers**.
Only use professional destinations. A shortcut reruns the request on the
current phone and always needs a new review for file operations.

Choose **End session** before handing over the workstation. The app clears
the customer's temporary chat, searches, selections and previews. Archives,
the isolated journal, managed trash and recovery records remain on disk.
Operator mode separates workspaces inside the app. Anyone with access to
the Mac user account can still have access to local files. Keep the computer
and storage under the operator's control.

### Desktop assistant and billing

Checking the phone, scanning, filtering and previewing files run on the Mac.
In the plugin your question is already part of a Codex or Claude Code
conversation. In the desktop app you choose when to submit a provider request.

- **Codex** offers [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source/sign-in)
  for eligible plans. Review the app name in your browser before authorizing.
- **Claude** in the app uses a personal Claude Console API key with API
  billing. The plugin remains available in the official Claude Code client
  with its [own sign-in](https://code.claude.com/docs/en/legal-and-compliance).
  The app never imports the client’s credentials.
- **Personal API** is a separate choice and may incur charges. Use the dedicated
  key field. Never paste the key into chat. Reaching a plan limit never switches
  you to API billing.
- To explain storage use, the assistant receives your question and aggregate
  measurements. Leave personal details out of the question. Your local results
  stay available if the provider fails.

Common searches run locally. When connected, the app may send ordinary
phone questions and the measurements needed to answer them. For a
potentially sensitive request, check the recipient and proposed data
before allowing it. The app can replace recognized values with local
references. Detection has limits. Keep secrets out of the question.
Stop cancels the pending assistant request. Transfers have separate controls.

A green dot beside Codex means a ChatGPT session is saved and available
locally. Reopening the app checks `assistant status --provider codex --billing plan`
without contacting OpenAI. Access is confirmed on the next provider request.
Choose **Use local features only** to pause Codex across restarts.

In Codex or Claude Code, the current host can translate your words into a
[structured request](plugins/mobile-optimizer/skills/mobile-optimizer/requests.md).
The plugin checks that suggestion against your question and measures the
matching files without asking another model. Your host may still use tokens.
In the desktop app, the connected assistant can help identify filters
when you use unfamiliar wording. The file list and transfer destination
stay on your computer.

Try “Which apps haven't I used in six months?” to open the filtered app
list. Missing usage records stay separate. “What was the battery
temperature yesterday?” checks saved readings for that phone. You can
also ask to open a cleanup group or check performance. These requests
work locally without a provider account.

If you ask “Bring November photos to the computer”, choose **Copy** or
**Move** and specify the year if needed. If the selected files differ
from the search results, choose which set to use. Switching from Copy to Move or
Delete sets aside automatically selected images of uncertain origin.
Review each of those images individually before including it.

Choose the pencil in the sidebar to save a local phone name. Overview
shows it alongside the reported model. Save an empty name to reset it.

“Do I have any PDFs?” shows matching documents and their total size.
Use `files scan --extension pdf` from the plugin. Repeat the option to
include another format such as GPX. Matching uses the final extension.

“Show me the 5 largest videos” applies an editable local filter. The plugin
equivalent is `files scan --category video --largest 5`. Matches appear
largest first, without selecting files or sending a question to the provider.
“Show the latest 5 photos” replaces the previous filter with
`files scan --category photo --latest 5`. It uses the date evidence for each
source and keeps uncertain dates separate. Ask for images to include
screenshots. A successful new search clears previous marks. Use Undo to
go back. A refinement keeps manual exclusions.

For photo and image searches across all sources, the app can use a
verified capture date when Android has no download date. If you ask
specifically for the download date, the app keeps those files separate.

“Copy the 5 largest images” selects the files and activates **Copy**.
You can also select files by hand and say “Copy to the network drive”.
With no files selected or specified, the app asks what to copy.

“Copy the last 2 recorded videos to the PC” uses camera videos with a known
capture date. In **Settings**, open **Destinations**. For the saved
folder, set **Destination type** to **Computer** or **Network drive**.
If several folders match, choose one. Put a name in quotes to match only
that name. You can also choose a folder or a mounted volume and click
**Review copy**. Saving the folder for future use is optional. Only **Confirm copy** starts the transfer.

Use **Filters** to adjust the category, source, order or count. Open file
name, dates or size for more options. **Accessible folders only** explains
which locations the scan skipped when that information is available.

Ask “What percentage of storage is free?” to get a provider explanation.

Try “Why is my phone slow?” to check available storage, memory,
battery temperature and CPU activity. A single reading cannot establish
the cause. “What should I do first?” shows priorities from the local
analysis. “Free 10 GB without touching photos” opens the editable desktop
plan with the exclusion enabled. For videos, audio and installers only,
try “Free 20 GB from files only without losing photos”.

“Set animations to 0.5x” opens a review. For app changes, specify a single
exact app name or package and the operation. Restoring access to a factory
app requires its recorded package. Review the consequences in the relevant
section. Typing “yes” cannot apply changes.

The assistant starts with 10,000 tokens per request. Change the budget in
assistant settings. Details show reported usage or an estimate when exact
figures are unavailable. With a ChatGPT plan the local cap is approximate.
Actual usage can exceed it. Local searches make no provider calls.
If a request stops early, check what was completed and why. Continuing
after a limit starts a new allowance with the same provider and billing.

Ask “What can you do?” for actions available with the current phone.
“Go back to the PDFs” recalls a previous search after checking the files
again. A conversation keeps up to 20 local views. If the files have
changed or the view is unavailable, repeat the search. No earlier
operation approval carries over.

Open **Saved phrases** in **Settings** or **Conversations**. Try
“heavy rotation” with the meaning “Show the 5 largest videos”. Review
the meaning and save it. Repeat the phrase to search the current phone locally. Edit,
disable or forget it in the same panel. Use neutral phrases without
names or paths. Running a transfer never teaches the app a phrase.
After accepting a suggested file type, use **Conversations** to review
the filters separately before saving. Unknown words are masked. If a
destination becomes ambiguous, check the folders in **Settings**.
A saved phrase can open a review but cannot confirm it.

For a mounted NAS, save its folder as a **Network drive**. Then ask
“Move all photos to the NAS”. Review the phone, destination and counts.
A move removes each original only after verifying a matching copy.
Choose Copy to keep the originals. If the share is missing, reconnect
it or choose a destination explicitly.

Automatic is the default model choice. Change it for the next question.
A catalog entry does not guarantee access. Open the response details to
review the reported model, shared data, request tokens and session totals.
Missing measurements stay unknown. Any cost estimate is separate from the
provider’s bill.

Try “Move all photos from summer 2024”. The app opens Files with editable
criteria and a selection. Uncheck a photo, then type “Exclude July”.
Undo reverses the last edit. Locally recognized requests need no account.
For more complex questions the provider can propose filters for local
validation. You still approve the final action. Searching for “sea” in
filenames is different from recognizing a beach in an image. Content
recognition is unavailable.

Try “Free 20 GB without touching photos or videos from 2024 onward”.
Adjust the proposed files or target and check the remaining shortfall.
For example, excluding 2023 from a 20.4 GB selection might leave 7.5 GB,
still 12.5 GB short. A copy frees zero space on the phone. For a move,
choose a destination, review the list and compare the actual change
after completion with the estimate.

#### Conversations on this computer

Open **Conversations** in the phone profile to reopen or erase a discussion.
History starts on. Turn it off to stop saving new turns or start a temporary
chat. The app stores text in `conversations/history.sqlite3` in the local
data folder with user-only permissions and no additional encryption.
Opening old text never restores approval. Deleting a conversation leaves
activity, saved preferences and any history kept by the provider untouched.

With the phone disconnected, try “What changed yesterday?” or “How much
space was free?”. These local answers use the selected profile’s activity
or the date of the stored report. Reconnect for a current measurement.

### `/mobile-files`

“Show me the files on my phone.” Browse accessible shared files, including
downloads and chat media, without selecting anything. The app shows early
results during the scan. Cancelling or encountering unreadable folders can
leave totals incomplete.

```sh
python3 plugins/mobile-optimizer/scripts/mobile_optimizer.py --json files scan --stream
```

“Select these files” marks the rows and calculates their size. You can
exclude items, narrow the results and undo your last edit. During a scan,
Select all covers the matches already available. For automation,
`--json files select` takes the selection on standard input. Selecting
never transfers or deletes a file.

“Show me WhatsApp videos with beach in the name.” Combine source, type,
name and size. WhatsApp Business is a separate source. A screenshot-like
name can be a clue. Review uncertain matches before marking them.

```sh
python3 plugins/mobile-optimizer/scripts/mobile_optimizer.py files scan --source whatsapp --category video --name beach
```

“Show my summer 2024 photos” uses an editable June 1 to August 31 range,
inclusive. Camera photos use capture evidence then a valid filename date.
For “WhatsApp in 2026”, check the date source. A file date cannot prove
when a message arrived. Uncertain results stay separate.

```sh
python3 plugins/mobile-optimizer/scripts/mobile_optimizer.py files scan --category camera-photo --date-from 2024-06-01 --date-to 2024-08-31
```

To copy, mark files, choose **Copy** and select a Mac folder, external drive
or mounted NAS. You can remember or forget that destination for this phone.
Review the list, path and size before confirming. The app verifies content
with SHA-256 and keeps originals on the phone. It reuses an identical file
at the planned path and never overwrites a different file.

Initially, photos and videos go into year and month folders. Other files
go directly into the destination. In **Settings → Transfers**, set the
default for all phones. You can keep original folders or put all files
together. In **Settings → Destinations**, choose a different layout for
one phone and folder or select **Use default**. **Edit** during review
changes only that transfer. From the CLI, inspect the general setting with
`transfer default-layout` and the effective choice for a folder with
`--serial SERIAL transfer layout --dest FOLDER`.

**Settings → Transfers** lets you search the whole destination for renamed
copies. This can take time on a NAS. The switch starts off and applies to
new Copy, Move and Offload plans across phones. An interrupted plan retains
its reviewed setting. Operator sessions stay isolated. To inspect the same
setting from the plugin or CLI, run `transfer duplicate-search`. Preview a
change with `transfer duplicate-search --set on` or `--set off` and append
`--confirm` to save it.

**Move** needs its own review and confirmation. Even an original archived
under a different name may be removed after verification. Changed or
unverified originals stay on the phone. Use **Activity** for this profile’s
past operations. For a local summary, run `--serial SERIAL journal --summary`
with optional `--date-from` and `--date-to` bounds. Other activity on the
phone can also affect measured free space.

During the transfer, follow the current step and completed file count.
In **Activity**, expand **Total active time** to compare the preview and
confirmed work. Time waiting for approval or a restart is excluded.
Copying includes writing to the destination, so a slow NAS can affect
that interval. Earlier entries may lack timings. With `--json`, add
`--phases` to watch progress on stderr separately from the result.

Stopping a transfer lets the current file reach a safe stopping point.
Check the result before unplugging the phone. A later deletion stays
blocked if the transfer fails. Review it separately after recovery.
Some NAS shares need temporary space for two copies of the largest file.
After an interruption a partial file may remain. Check conflicts before
resuming. Choose a new folder for a fresh plan if needed. The phone
keeps any original whose copy could not be verified.

If a cable comes loose, reconnect the original phone and storage. Check
`--serial SERIAL transfer pending` and review the job before resuming.
The app rechecks completed copies.

Use the grid or browse the list to inspect photos. Opening a preview never
marks the file. Thumbnails stay in memory during the session by default.
In **Settings**, keep them on the computer for this phone or clear them
independently of history and recoverable files.

Open audio, video and PDFs from the details panel. To bound memory use,
local previews accept photos and PDFs up to 16 MiB and audio and video
up to 48 MiB. Playback also depends on the Mac’s codecs. Details and
selection remain available for unsupported files.

“Select all screenshots and delete them from my phone” prepares an
editable selection. Review the list and trash volume. Only after approval
does the engine copy each file to trash on the computer or chosen external
drive, verify it and remove the original. If the drive is missing or full
the operation never falls back to permanent deletion.

**Permanent deletion** requires a separate choice and fresh approval.
It creates no copy and cannot be undone. The CLI requires `--permanent`
both when planning and when applying the operation.

#### Computer trash

Open **Computer trash** to see how much space each disk uses for recovery.
The default retention is 30 days. Choose 7, 15, 30, 60 or 90 days per disk,
or manual removal only. Shortening retention makes older copies eligible
sooner. Review and confirm removal of expired copies or emptying the trash
separately. Both are permanent. Reconnect a missing disk to check its copies.

Choose **Recover to computer** to save one verified copy to a folder,
even without USB. Review the destination before confirming. Pick a
different folder if the file already exists. The trash copy stays intact.

**Restore to phone** is the only file upload allowed. Reconnect the original
phone and review one trash entry and its original shared-storage location.
The parent folder must exist and the filename must be free. After approval,
the app writes and verifies the file. Allow temporary space on the computer
for one copy. The recovery copy stays available. Android may assign a
new modification time even when the file contents match. This can affect
date filters and archive folders based on modification time.
An interruption can leave an incomplete file. Inspect it before retrying,
or recover to a computer folder instead.

#### Several requests together

“Move the 2023 photos to the NAS and delete that year’s screenshots”
can match a screenshot twice. Assign each overlap to the transfer or
trash, or skip it. The estimate counts a file once. Check the NAS folder
and review each operation separately. Declining one never approves the
other. A changed file or missing destination requires another review.

### `/mobile-cleanup`

In **Overview → Plan to free space**, set a target and choose files,
cleanup actions and apps. Use a completed analysis or measure options on
demand. A 10 GB target with 8.2 GB selected leaves 1.8 GB. Copying saves
no phone space. The estimate counts a file or cache only once. **Keep
photos** also excludes unclassified files and app removals that could
discard originals. Review each change separately. The CLI uses
`space scan` and `space edit` to prepare this plan. Choose **Review next
step** or preview `space step` to check the targets and how to recover
them. Each approval covers one operation. An incomplete transfer blocks
dependent changes. Compare the observed free space with the original
target after each step.

In **Storage → Cleanup**, open a group and review the files you want to
keep. For personal files, leave the original in place, archive it or use
verified computer trash. If the trash volume is disconnected or full,
reconnect it or free space before retrying. Permanent deletion has no undo.
Removing empty folders frees no file bytes. Paths excluded from public file access,
including protected cache folders, are for inspection only. For generated
thumbnails or empty folders, review one group with `cleanup technical`. These actions
have no recovery copy. Confirm only the group you reviewed.

Finds what can be deleted and groups it. You choose the groups; you can ask what is inside a group before deciding.

```text
/mobile-cleanup
```

> "What can I delete safely?" · "Show me what is in the whatsapp-sent group."

| Group | What | Items | Size | Holds media |
| --- | --- | ---: | ---: | --- |
| app-caches | App caches | - | 1.0 GB | no |
| whatsapp-sent | WhatsApp copies of sent media | 3,769 | 1.9 GB | yes |
| app-installers | App installer files | 4 | 310.0 MB | no |
| temp-files | Temporary files | 7 | 12.4 MB | no |
| empty-folders | Empty folders | 5 | 0 B | no |

Groups:

- `app-caches`: the cache of every app. Apps rebuild what they need.
- `temp-files`: `.tmp` and `.temp` leftovers.
- `thumbnail-cache`: preview images the gallery rebuilds.
- `gallery-bin`: items already in the gallery's recycle bin.
- `app-installers`: `.apk` files left after installing.
- `whatsapp-sent`: the copies WhatsApp keeps of what you sent.
- `empty-folders`: folders with nothing inside.

A group that holds photos, videos or audio is deleted only when you ask for that group explicitly, after the agent warned you that those files may exist nowhere else. The private folders of apps (`Android/data`, `Android/obb`) are never touched. Explicit `cleanup apply` permanently removes whole selected groups.

### `/mobile-performance`

**Diagnostics → History** shows dated measurements and comparisons for
the selected phone, even offline. Choose 7, 30 or 90 days or enter dates.
From a terminal, use `--serial SERIAL diagnostics --days 30`. The app
keeps 90 days by default. Reducing retention permanently removes older
diagnostics for this phone. Trash, Activity, conversations and storage
reports have separate policies. Automatic checks stay out of History.

Open **Diagnostics → Performance** to inspect processes on demand.
Start with five processes per list and change the limit if needed. The
plugin uses `performance report --top 5 --redact-processes` for chat.
Inspect process names locally. A process using 100% occupies one core.
Open **Technical details** for process rankings. After compilation,
**Compare readings** shows the two samples. Only Android can confirm the
request. It may skip apps, and an unconfirmed result is no reason to repeat
the operation. A single change in CPU
load cannot establish the cause of a slowdown. Clearing caches affects all
apps and they may take longer to open while they rebuild their caches.

**Cleanup** and **Performance** share one cache action. Clearing it has no
undo. Closing cached background apps may only free RAM briefly. Compiling
apps can take several minutes and warm the phone. For one of these actions,
preview `performance apply trim-caches`, `performance apply kill-background`
or `performance apply compile`. Repeat the chosen command with its
`--review TOKEN --confirm` only after review. If the phone disconnects,
check the result before attempting another change.

In **Performance**, choose **Animation duration** to turn animations off,
halve their duration or use the standard duration. The preview shows three
settings. This changes how transitions look. Processor speed stays the same.
Use **Activity** to review restoring the original values while the phone
still has the recorded settings. The CLI previews are
`performance apply animations --scale 0.5` and
`performance apply restore-animations --record ID`.

Measures first: memory, swap, the five processes using the most memory, the five using the most CPU, animation settings, battery temperature. Then proposes only the actions the numbers justify, applies the ones you approve, and measures again.

```text
/mobile-performance
```

> "The phone feels slow, can you check?" · "Halve the animations."

| RAM total | RAM available | Swap total | Swap free |
| ---: | ---: | ---: | ---: |
| 10.3 GB | 2.9 GB | 4.0 GB | 0.8 GB |

| Process | Memory |
| --- | ---: |
| system | 601.4 MB |
| com.google.android.gms | 463.7 MB |
| com.android.systemui | 384.8 MB |

Actions:

| Action | What it does | Undo |
| --- | --- | --- |
| `kill-background` | Closes cached background apps. Apps with an active service keep running, so notifications keep arriving | not needed |
| `trim-caches` | Drops every app cache | not needed; caches are rebuilt |
| `animations` | Sets the three animation scales to 0.5, 0 or 1.0 | recorded in the journal |
| `compile` | Recompiles apps from their usage profile; useful when Android did not do it while charging | not needed |

### `/mobile-apps`

In **Apps**, search by name or package and adjust the 60-day inactivity
filter. Android may lack usage records, so unknown usage is listed separately.
The chat workflow uses `apps list --unused-days 60 --summary` for aggregate
results. To see the full local inventory, use `apps list --unused-days 0`.
Size estimates can lag behind a change. Check the package and profile before
confirming. Resetting an app removes local accounts, settings and offline
content but keeps the app installed.

Lists the apps you installed by size and by how long ago you last opened them, the preinstalled apps that are known to be removable, and the preinstalled apps holding the most data.

```text
/mobile-apps
/mobile-apps 90
```

> "Which apps haven't I opened in three months?" · "Remove the news feed that came with the phone."

| Package | Total | Data | Last opened | Days idle |
| --- | ---: | ---: | --- | ---: |
| com.example.news | 652.0 MB | 498.1 MB | 2026-03-02 14:10:09 | 271 |
| com.example.game | 118.3 MB | 22.0 MB | unknown | - |

Review one app at a time. From the CLI, preview `apps uninstall PACKAGE`
or `apps clear-data PACKAGE`. After checking the phone, package, version and
effect, repeat that command with `--review TOKEN --confirm` using the token
from the preview. If the app or its protections change, review it again.

- **Uninstall an app you installed.** The app and its data are deleted.
- **Remove a preinstalled app from your profile.** The factory copy remains. Restoring access cannot recover deleted data.
- **Clear the data of an app.** The app returns to its just-installed state.

For an eligible factory app, open **Activity** on the original phone and
review restoring access. On the CLI, preview `apps restore-access RECORD`
using the removal record, then confirm that review separately. The app
must still be available as a factory copy. This restores access only.

The plugin refuses to touch what the phone needs to work: the system interface, the phone and messaging apps, Google services, and the keyboard and home screen currently in use.

### `/mobile-offload`

Moves photos and videos off the phone into a folder you choose: a local disk, an external drive, or a mounted NAS share. By default, files land in `year/month` folders, dated from the file name or, failing that, from the modification time.

```text
/mobile-offload /Volumes/nas/photos
/mobile-offload ~/Pictures/phone video before 2026
```

> "Move every video older than 2026 to /Volumes/nas/photos, then delete them from the phone."

In **Files → Archive by year**, review DCIM, Pictures and Movies or edit
the folder list. Choose photos, videos or both. The cutoff excludes the
year you enter and later years. Set a minimum size if needed and check
the totals by year before choosing Copy or Move. Incomplete results cover
only accessible files. Include chat folders explicitly if needed.

The preview calculates a digest for each selected source, which can take
time for large videos. Create a fresh preview for older Offload plans that
lack source evidence, volume identity or the search preference.

For each file the tool:

1. computes its SHA-256 on the phone;
2. checks the planned path and, only with recursive search enabled, other locations. Reuse requires a matching SHA-256 digest.
3. otherwise copies it under a temporary name, computes the SHA-256 of the copy, and keeps it only if the two match;
4. deletes the file from the phone only after step 2 or 3 succeeded.

| Outcome | Files | Size |
| --- | ---: | ---: |
| ALREADY-ARCHIVED | 365 | 41.2 GB |
| COPIED | 15 | 2.8 GB |

A file whose name is taken in the destination by a *different* file is kept on the phone and reported; nothing is ever overwritten. Media received in chat apps is left alone unless you name its folder. Say "copy only" to keep the originals on the phone.

### `/mobile-health`

In **Overview**, open a reading for details in **Diagnostics → Health**.
Use `health --summary` for the lightweight readings from the CLI.
Battery charge and battery condition are separate. A missing temperature
means the phone did not provide a reading. The desktop summary leaves
the additional security checks in the existing command-line report.

A quick, read-only look at the state of the phone.

```text
/mobile-health
```

> "Is there anything strange on this phone?"

| Check | Value | Status |
| --- | --- | --- |
| Verified boot | green | ok |
| Bootloader | locked | ok |
| Security patch | 2026-10-01 (59 days old) | ok |
| Accessibility services | none | ok |
| Wireless debugging | off | ok |
| Apps installed outside a store | com.example.byhand | info |
| Battery health | good | ok |
| Free storage | 54% | ok |
| Days since restart | 20 | info |

### `/mobile-security`

| CLI command | What it does | Changes the phone |
| --- | --- | --- |
| [`security scan`](#scan-installed-apps) | Inventories apps and scans accessible installed APKs with local ClamAV signatures | No |
| [`security check-aura`](#check-for-unity-aura) | Checks profiles for documented Unity Aura packages such as AppCloud | No |
| [`security observe-ad [--after PREVIEW]`](#investigate-a-popup-and-review-removal) | Compares the visible app overlay before and after you dismiss a popup | No |
| [`security uninstall --report REPORT PACKAGE`](#review-and-uninstall-an-app) | Previews the removal of one app backed by a scan, Aura check or popup report | With `--confirm` |
| [`dns plan`](#enable-or-restore-dns-ad-filtering) | Saves the current Private DNS settings and previews the selected provider | No |
| [`dns apply --plan PLAN`](#enable-or-restore-dns-ad-filtering) | Previews or applies the saved DNS change and checks name resolution after applying it | With `--confirm` |
| [`dns restore --plan PLAN`](#enable-or-restore-dns-ad-filtering) | Previews or restores the previous Private DNS settings from the same plan | With `--confirm` |

For the terminal examples below, start at the repository root and run `cd plugins/mobile-optimizer/scripts`. Keep the phone connected by USB. If several devices are attached, put `--serial SERIAL` before `security` or `dns`. In chat, use `$mobile-security` in Codex or `/mobile-optimizer:mobile-security` in Claude Code and describe the action you want.

#### Scan installed apps

```bash
python3 mobile_optimizer.py security scan
```

To start the scan, enter `$mobile-security scan` in Codex or `/mobile-optimizer:mobile-security scan` in Claude Code. The scan inventories apps in the primary personal profile (Android user 0). The report lists each package, version, installer and available display name. The computer uses ClamAV to check accessible installed APKs, including splits. It keeps temporary copies inside a private local folder for the duration of the scan. Downloads, private app data, work profiles and Secure Folder are outside its scope.

The command prints the scan coverage and saves the full report on the computer. Use the report path printed in the output if you want to review the removal of a detected app.

##### Set up local ClamAV

###### macOS with Homebrew

Install ClamAV and create the updater configuration if it is missing.

```bash
brew install clamav
cd "$(brew --prefix)/etc/clamav"
if [ ! -e freshclam.conf ]; then
  cp freshclam.conf.sample freshclam.conf
fi
```

Open `freshclam.conf` with `nano freshclam.conf` or another editor. Comment out
the standalone line `Example` by changing it to `#Example`, then save the file.
Run `freshclam` as your Homebrew user to download the initial signatures.
Homebrew stores the databases under `$(brew --prefix)/var/lib/clamav` by default.
[ClamAV setup with Homebrew](https://docs.clamav.net/manual/Installing/Packages.html#homebrew)

###### Linux and Windows

- **Debian or Ubuntu.** Run `sudo apt install clamav clamav-freshclam`. The
  package provides `/etc/clamav/freshclam.conf` and uses `/var/lib/clamav` for the
  databases. The `clamav-freshclam` service normally downloads the initial
  signatures. For other Linux distributions, follow the package instructions
  for `clamscan` and `freshclam`.
- **Windows.** Install the official build or extract its ZIP to a writable
  directory. Add the directory containing `clamscan.exe` and `freshclam.exe` to
  PATH, then reopen the terminal and agent. In the installation directory, copy
  `conf_examples\freshclam.conf.sample` to `freshclam.conf` if it is missing and
  comment out the `Example` line. Run `freshclam.exe` with write access to the
  database directory, which defaults to `database` inside the installation.

[ClamAV installation](https://docs.clamav.net/manual/Installing.html) ·
[FreshClam configuration](https://docs.clamav.net/manual/Usage/Configuration.html)

##### Update existing signatures

On Homebrew, run `freshclam` again from any directory, using the configuration
you created once. Use `freshclam.exe` on Windows.

```bash
freshclam
```

On Debian or Ubuntu with systemd, restart the running updater with
`sudo systemctl restart clamav-freshclam` for an immediate check, then read the
result with `journalctl -u clamav-freshclam -n 30`. If you manage updates
manually and the service is stopped, run `sudo freshclam`.

Wait for the updater to finish. A line ending in `is up-to-date` means that
database already has the latest revision. Review any errors before using the
scanner. [Signature updates](https://docs.clamav.net/manual/Usage/SignatureManagement.html)

##### Verify the signature database

After the first download and after updates, run `clamscan --version`
(`clamscan.exe --version` on Windows). A working setup prints a line like this.

```text
ClamAV 1.5.5/28204/Mon Dec  7 07:25:44 2026
```

`1.5.5` is the scanner version, `28204` is the local daily database revision,
and the date is when that database was built. If the output shows only the
scanner version, ClamAV could not read a daily database. Run the updater and
verify again. To check that the scanner can load the signatures and complete a
scan, run this from the repository root or replace `README.md` with the path to
a small, known harmless text file.

```bash
clamscan --no-summary README.md
```

Expect `OK` and exit code `0`.

The scan uses existing local signatures. A detection names the component and the signature. “No detection” covers only examined components. “Incomplete coverage” identifies skipped components, even when another split had a detection. If the scanner or its signatures cannot be used, you still get the inventory and the reason antivirus coverage is unavailable. The scan invokes no online reputation service and makes no DNS changes.

#### Check for Unity Aura

Enter `$mobile-security check-aura` in Codex or `/mobile-optimizer:mobile-security check-aura` in Claude Code.

```bash
python3 mobile_optimizer.py security check-aura
```

The check uses a local catalog of Android package IDs linked to Unity Aura, including AppCloud and carrier variants. It checks documented IDs across manufacturers and uses the phone's manufacturer and model to add context and look for additional candidates. An unfamiliar package matching a name or family pattern is listed for review. The check reads package metadata over USB without scanning APKs or contacting a remote service.

The default report covers the primary personal profile (Android user 0). It lists additional profiles so you can choose which ones to check. Add one `--profile` per selected ID, for example `--profile 10`. If Android withholds a profile's inventory, the report marks it as unverified. Additional profiles are read-only.

The report shows the package, version when available, whether it is enabled or disabled, and selected permissions with Android's reported grant when available. Android may enforce additional access controls. An exact catalog match in the primary profile can support a removal preview when the installed identity is verified and the package passes the protection checks. For an enabled match, the agent can show the preview. Ask for the preview if the package is already disabled.

#### Investigate a popup and review removal

From the terminal, run the first observation while the popup is visible.

```bash
python3 mobile_optimizer.py security observe-ad
```

If the tool finds a candidate, it prints the package, window type, observation time and path to a local preview. Dismiss only the popup by hand and run the second observation promptly. Replace `PREVIEW` with the printed path. The preview expires after two minutes.

```bash
python3 mobile_optimizer.py security observe-ad --after "PREVIEW"
```

The tool checks that the overlay disappeared and that the installed app still matches the first observation. A successful attribution saves a final evidence report. An ambiguous observation stays marked for review.

Open a **local** Codex or Claude Code chat on the computer connected to the
phone by USB. Keep the phone unlocked. When the popup appears, leave it
visible and send the message for your agent.

| Agent | Message to send in chat |
| --- | --- |
| Codex | `$mobile-security An ad popup is visible on the phone. Start the guided check.` |
| Claude Code | `/mobile-optimizer:mobile-security An ad popup is visible on the phone. Start the guided check.` |

1. **Wait for the first observation.** If the agent finds a candidate window,
   it will ask you to dismiss only the popup by hand on the phone.
2. **Finish the check in the same chat.** As soon as you dismiss the popup,
   reply “I dismissed only the popup. Finish the check you started.” The agent
   reuses the saved preview. If the candidate disappeared and attribution is
   reliable, it shows the app and evidence. An uncertain origin stays marked
   for review. Restart the first observation if the preview expired.
3. **Ask for the removal preview.** If the report attributes the popup to an
   app, say “Show me the removal preview for `com.example.app`.” Use the
   package listed in the report. The agent shows the version, evidence, data
   impact and undo information.
4. **Approve after reviewing the preview.** If you decide to proceed, say
   “I approve uninstalling `com.example.app` as shown in the preview.” Approval
   applies to that app and version. An updated or replaced app requires a
   fresh report and approval.

For a notification, long-press it on Android to see which app posted it. A
known website sending notifications through a browser can be handled in that
site's permissions.

#### Review and uninstall an app

Use `--report` with the path printed by `security scan`, `security check-aura` or a successful second `security observe-ad` observation. Replace `com.example.app` with the exact package in the report.

```bash
python3 mobile_optimizer.py security uninstall --report "REPORT" com.example.app
```

The scan report must contain an antivirus detection for that package. An Aura report must contain a documented exact match with a verified identity in the primary profile. A popup report must identify the app from both observations. The command checks that the installed app still matches the recorded identity and shows the evidence, version, impact on app data and available undo information. To proceed after reviewing the preview, repeat the same command with `--confirm`. If the app has changed, create a fresh report and preview.

#### Enable or restore DNS ad filtering

Run one of these commands to create a plan for AdGuard Public DNS or a custom provider. Replace `dns.example.org` with the provider's hostname, using only the hostname.

```bash
python3 mobile_optimizer.py dns plan --provider adguard
python3 mobile_optimizer.py dns plan --hostname dns.example.org
```

Use the path printed by `dns plan` in place of `PLAN`. `dns apply` checks that the current settings still match the plan. Review the preview, then repeat with `--confirm` to apply it.

```bash
python3 mobile_optimizer.py dns apply --plan "PLAN"
```

To restore the saved settings after an applied or interrupted change, preview `dns restore` with the original plan. Repeat with `--confirm` to restore the previous mode and hostname.

```bash
python3 mobile_optimizer.py dns restore --plan "PLAN"
```

Choose **AdGuard Public DNS** or supply a custom Private DNS hostname only if
you want a DNS filter. The provider receives the domains requested by the
phone. App and browser traffic that bypasses Android's resolver and ads served
from the same domain as the content can escape the filter.

The preview shows the former DNS mode and hostname and how to restore them
from **Settings → Private DNS**. Keep the phone on USB after approving the
change. The tool verifies resolution from the phone and attempts to restore
the saved setting if the check fails. The check sends ordinary DNS requests,
including a randomized hostname under Google's Android DNS validation domain.
If USB is disconnected, use the saved instructions and the Android Settings
search for **Private DNS**. Restore the exact previous mode and hostname shown
in the preview. The journal includes the plan for restoring a successful change.
[Android Private DNS](https://support.google.com/android/answer/9654714) · [AdGuard Public DNS](https://adguard-dns.io/en/public-dns.html).

## How changes are kept safe

- **Dry run by default.** Every operation that changes the phone only describes what it would do, unless it is run with `--confirm`. The agent adds that flag after you approve, never before.
- **Plans.** Cleanup and offload first write a plan file with the exact list of files. The step that deletes takes the plan as input: it cannot delete anything that was not shown. A plan made for one phone is refused on another.
- **Per-group approval.** You approve groups, not single files, and you can look inside a group first.
- **Media needs more.** Photos, videos and audio are deleted only with a verified copy elsewhere or on your explicit request.
- **Guard rails in code.** Paths outside shared storage are refused. Protected packages are refused. These checks are in the scripts, not in the agent's goodwill.
- **Journal.** Every applied change is recorded with the command that undoes it, when one exists. Ask "what did you change on my phone?" to see it.

## Where reports are stored

Plans, per-file reports and the journal are written on the computer, under:

```text
~/.mobile-optimizer/<device serial>/<date-time>/
```

The scan stores package and component results locally. Updating signatures contacts ClamAV's database service. These files list your file names and installed apps: keep them out of shared folders and repositories. Set `MOBILE_OPTIMIZER_HOME` to use another folder.

Under the same home folder, `profiles.sqlite3` stores local labels,
`transfers/` stores plans, progress and recovery references, and
`chatgpt/` can contain authorized session data. Protect the whole folder.
Choosing external trash leaves these records on the computer.

## Use it without an agent

The scripts work on their own:

```bash
git clone https://github.com/CodeGeeksAI/mobile-optimizer.git
cd mobile-optimizer/plugins/mobile-optimizer/scripts
python3 mobile_optimizer.py doctor
python3 mobile_optimizer.py storage --top 50
python3 mobile_optimizer.py cleanup plan
python3 mobile_optimizer.py --help
```

Add `--json` before the command for machine-readable output.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `adb not found on PATH` | adb is not installed, or the terminal was opened before installing it | Step 1, then open a new terminal |
| `adb devices` lists nothing | Charge-only cable, USB debugging off, or locked screen | Try another cable and port; repeat step 3; unlock the phone |
| `unauthorized` | The prompt on the phone was not accepted | Unlock and accept. No prompt: **Developer options > Revoke USB debugging authorizations**, then plug again |
| `offline` | Stale connection | Unplug, run `adb kill-server`, plug again |
| `no permissions` on Linux | udev rules missing | Install the Android udev rules of your distribution (`android-sdk-platform-tools-common` on Debian and Ubuntu, `android-udev` on Arch), then plug again |
| USB debugging is greyed out (Samsung) | Auto Blocker is on | Turn it off in **Security and privacy** |
| Changes refused on Xiaomi | **USB debugging (Security settings)** is off | Turn it on in Developer options |
| `several devices attached` | More than one phone or emulator | Tell the agent which serial to use |
| The connection drops mid-run | The phone locked or the cable moved | Keep the screen unlocked; run the command again. Offload resumes safely: files already moved are skipped |

## Tested on

| Computer | Phone | Result |
| --- | --- | --- |
| macOS (Apple Silicon), adb 1.0.41, Python 3.15 | Samsung Galaxy S21 Ultra (SM-G998B), Android 15, One UI 7 | the workflows this plugin automates were run by hand on this phone |

Linux and Windows are documented and covered by the automated tests, which run against a simulated phone, but were not tried on real hardware by the authors. Reports from other phones and systems are welcome as issues.

## Development

```bash
make hooks      # once: install the pre-commit hooks
make check      # everything CI runs: lint, workflow lint, tests, validation
make codex      # regenerate the Codex skills after editing a command or the skill
```

- The Claude Code commands in `plugins/mobile-optimizer/commands/` and the skill in `plugins/mobile-optimizer/skills/` are the source. The Codex skills in `codex-skills/` are generated; do not edit them.
- Support for another phone brand is a JSON file in `plugins/mobile-optimizer/data/vendors/`.
- `README.md` and `LEGGIMI.md` are kept in step: a pull request that changes one changes the other.
- Every pull request to `main` requires one release label. Use `patch_release`, `minor_release` or `major_release` to publish after merge, or `no_release` for a merge without publication. See [release operations](docs/releasing.md).

## License

[MIT](LICENSE). Copyright (c) 2026 CodeGeeks.
