# Mobile Optimizer for Mac

[Italiano](guida-utente.md) · [Developer guide](../../desktop/README.md)

Need to save a video or make room for a trip? Start with **Copy** to keep the original on your phone. Choose **Move** only when you want to remove the original after verifying the copy. You need an Apple Silicon Mac, an Android device and a USB data cable.

The screenshots are cropped from the running app with an Android tablet connected. Your readings will vary. The first public desktop release is in preparation.

## Install the app

1. Visit [project releases](https://github.com/CodeGeeksAI/mobile-optimizer/releases). Look for **Mobile-Optimizer-macOS-arm64.zip** in the release matching this guide. A plugin-only release has no Mac download.
2. Download the ZIP. For an optional integrity check, download **SHA256SUMS** too. In Terminal type `shasum -a 256` followed by a space, drag the ZIP into the window and press Return. Compare the output with the ZIP entry. Stop if they differ.
3. Double-click the ZIP, drag **Mobile Optimizer** into **Applications** and open it from Finder. Python is included.
4. This build has an ad hoc signature. Apple has neither verified the developer identity nor notarized this app. If macOS blocks first launch because the developer is unidentified, continue only if you know and trust the source. After trying to launch it, go to **System Settings → Privacy & Security → Open Anyway** if available. Stop if macOS reports damage or malware. [Apple guidance](https://support.apple.com/en-us/102445).

## Connect Android

1. If prompted for ADB, review the license and choose whether to install Google's tools on the Mac. ADB lets the computer communicate with Android. You can defer setup and try again later.
2. On the phone, open device information and tap **Build number** seven times to enable developer options if needed. The location varies by manufacturer. Enable **USB debugging** in **Developer options**. See the [Android guide](https://developer.android.com/tools/adb).
3. Unlock the phone, connect it and authorize USB debugging only for your own Mac. Check the device selected in the sidebar. If two devices are connected, choose the right one before proceeding.
4. You can turn off USB debugging when finished. Enable it again for your next reading.

## Understand storage

In **Overview**, select **Analyze phone** for a set of local readings. Before a trip, try **Plan to free space**, enter a target such as 5 GB and select **Keep photos**. Review one action at a time. The plan estimates how much space you could reclaim. Check actual free space after each step.

![Overview with 67.2 GB available and the option to plan a space recovery](images/overview-en.webp)

Open **Storage**. This device has 105 GB in total and 37.8 GB in use. The app can read 9.7 GB of files directly. The difference also includes system and private app data.

![Whole device capacity, accessible files and storage by file type](images/storage-en.webp)

Select a folder under **Files to measure** and check the path and time of the reading. Use **Refresh** to repeat the measurement. **Entire device** and cached Android categories always refer to the whole device. **Accessible files** and **Files by type** follow the measured folder. A partial scan may omit files.

## Copy your first file to a Mac or NAS

1. Open **Files → Filters**. Choose a type and narrow the dates if needed. Preview a file, then tick its checkbox. Previewing a file leaves your selection unchanged.
2. Choose **Copy** and a destination. To use network storage, first open the shared folder in Finder. You can give it a name to reuse later.
3. In **Review copy**, check the phone, count, size and folder. Expand the details to inspect individual paths. If anything is missing, check the filters and exclusions before confirming.
4. Confirm and keep the device connected. Wait for verification, then open the destination file in Finder. The original stays on the phone.

![Shared file controls showing filters, sources and selection](images/files-en.webp)

**Move** frees space only after the app verifies the contents and can remove the original. An existing identical copy may also allow removal. If the same name belongs to different content, the app leaves that file intact. Choose another folder and review again.

### Folders and duplicates

In **Settings → Transfers**, choose **Default folder organization** for all phones. The initial setting, **Year and month**, groups photos and videos by date. Other files stay in the chosen folder. To turn off date folders, choose **All files in the chosen folder** or **Keep original folders**.

For a specific folder, open **Settings → Destinations**. You can set **Folder organization** before choosing a folder. If the folder already has a saved setting, the app shows it for review. Adjust it if needed and save. To change it later, click **Edit** beside the destination name. This choice applies to this phone even when you select the same folder directly. Choose **Use default** to follow the general setting again.

For one transfer, click **Edit** during review, change **Folders for this transfer only** and check the new paths before confirming.

![Language, appearance and the disabled duplicate search preference](images/settings-en.webp)

**Search the entire destination for duplicates** starts off. Enable it to find renamed files in other folders. On a large NAS this can take minutes. The preference applies to all phones and the plugin. SHA-256 verification and overwrite protection stay on either way.

### If a transfer stops

Reconnect the same phone and volume. Look for interrupted transfers in **Files**, select **Resume** and check the new review. Open the operation in **Activity** to see verified copies, retained originals and available timings. If the outcome is uncertain, check both locations before retrying.

## Clean up and recover files

Open **Storage → Cleanup**. Inspect each group and distinguish caches from personal files. You may still need an installer. For personal files choose computer trash when available and check free space on the Mac before you confirm.

### Temporary files

1. Open **Temporary files**. The list starts with the 50 largest files. **Show more** loads the next batch. For large groups you can also load all files. Loading files does not select them.
2. **Select 100 loaded files** includes all 100 loaded rows, even those outside the screen. In a group of 222, the other 122 stay unselected. Check counts and sizes under **Selected files by folder**. Uncheck individual files or use **Clear selection**. Personal files must be selected individually.
3. Choose **Delete**, then **Local trash** to keep a verified copy on the computer or **Permanent deletion** to discard files without a recovery copy. **Review deletion** checks the files on the phone. Only the final confirmation starts removal.
4. If you see **Nothing was deleted**, check the reason. Missing files may have been moved or deleted earlier. Choose **Refresh list** and check **Activity** for previous operations.

After removal, the summary shows how many files were removed out of the total. Cleanup clears the selection and scans again. If the connection drops, check **Activity** and scan again before retrying.

### Recovery

- In **Computer trash**, choose an available copy. You can recover it to the computer while the phone is disconnected.
- To **Restore to phone**, reconnect the original device. The original location must be available and unoccupied. Check the result. The trash copy remains available.
- For a moved file, look up its destination in **Activity**. Changing retention does not immediately remove copies. Emptying trash permanently removes them.

## Apps

Use **Apps → List apps** and sort by size or time since use. **Unused** relies on recorded activity. **Usage unknown** means Android has no usage data to show. Check the name and package, back up important data and read the warnings before uninstalling. Protected apps cannot be removed. Restoring a preinstalled package cannot recover deleted personal data. Resetting an app keeps it installed and permanently clears its local data, including accounts and offline content.

## Health and performance

In **Diagnostics → Health** inspect temperature, battery condition, charge and space. A charge of 80% tells you how much energy remains. Check the condition reported by the device separately.

![Health readings and their explanations](images/health-en.webp)

In **Performance**, use **Repeat measurement** while experiencing a slowdown and again while idle. One CPU sample cannot explain a slowdown. Use **History** to compare available readings for the same device.

![Performance measurements and actions available for review](images/performance-en.webp)

Review one action at a time. App compilation may warm the phone and take several minutes. Android can skip some apps. If confirmation is missing, check the phone and **Activity** before trying again. A change in available memory alone does not demonstrate a speed improvement.

## Assistant and privacy

You can use the controls without an AI account. Try typing “Show me PDFs” and inspect the resulting filters. A request can prepare an operation. Only your approval in the review screen confirms it.

Before enabling an external service, read **Privacy** and check the information shared and the cost. **Conversations** and **Activity** serve different purposes. Deleting a conversation leaves the operation log available. A temporary conversation controls local history. The provider has its own retention policy.

### Saved phrases

A saved phrase is a personal shortcut. For example, type `heavy rotation` whenever you want to find the five largest videos. The app saves the request on your Mac for this phone’s profile. It runs a fresh local search each time without contacting an AI service. A large video you recorded yesterday might appear in today’s results.

1. Open **Settings → Saved phrases**. The gray text shows examples. Fill in both fields to enable **Review meaning**.
2. In **Phrase**, type `heavy rotation`. These are the words you’ll use to run the shortcut.
3. In **Meaning**, type `Show the 5 largest videos`. Use a complete request that makes sense on its own.
4. Click **Review meaning** and check that the summary reads **Show · Videos · Largest files · 5**. If it’s correct, check **This is what I mean**. Click **Remember phrase** when it appears.
5. With the same phone connected, type `heavy rotation` in the assistant field and send the request.

Choose a unique phrase without personal names or file paths. For privacy, the app may replace an unfamiliar word with `…` in the list. To use the shortcut, type the full phrase with the original word.

Use **Edit** to change the shortcut, **Disable** to pause it, **Enable** to turn it back on or **Forget** to remove it. You can also manage saved phrases in **Conversations** outside temporary chats.

**Saving a phrase never authorizes file changes.** A shortcut can prepare a copy, move or deletion. You still need to review the files and confirm the operation each time.

## Settings and updates

Choose the language and appearance in **Settings**. The system theme follows your Mac.

![Diagnostics in dark mode](images/night-en.webp)

Under **Updates**, click **Check for updates** to contact GitHub. If a new version is available, read the **Release notes**, choose **Download ZIP** and check the download. Finish transfers and quit the app before replacing it in Applications.

## Frequently asked questions

**Why is my phone missing?** Try a data cable, unlock the phone and check debugging and authorization. For a disconnected profile, look at the time of the last reading.

**Why is free space unchanged after copying?** Copy keeps the original. To reclaim space, use Move after checking the destination.

**What if a drive is missing?** Open it in Finder and check available space. Disconnecting a trash volume makes its copies temporarily unavailable.

**Do I need the plugin too?** No. The app includes the engine needed for local actions.
