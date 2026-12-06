# Android app security and ad filtering

## Goal

Help the owner of an Android phone identify installed apps associated with
malware or disruptive ads, understand the evidence and choose what to do.
Offer device-wide DNS ad filtering as an independent option.

The first release includes a local app security scan, a guided ad check,
confirmation of individual removal recommendations and optional DNS filtering.
It covers apps installed in the phone's personal profile over authorized USB
ADB. It checks accessible APKs, including split APKs. Files in Downloads and
other shared storage, app private data, work profiles and Secure Folder are
outside the scan's scope.

## App security scan

- One scan inventories the apps and checks the accessible APKs on the computer
  with a separately installed ClamAV engine. Show app name when available,
  package, installed version and installer when available.
- The report shows the scanner and signature date when available, the number
  of apps and APKs checked, findings per app, and the reason for every
  coverage gap. Distinguish a detection, no detection on scanned components,
  incomplete coverage and a scan that could not run. Preserve a detection
  even if another APK from the same app was skipped.
- If ClamAV or its signatures are missing, provide setup guidance and show
  the inventory with antivirus coverage marked unavailable. Run the scan with
  locally available signatures. A separate, owner-requested update can fetch
  signatures on the computer.
- Keep APK copies transient and local. Keep reports under the existing
  Mobile Optimizer local data directory. The default scan sends no app data
  to a remote service and makes no changes on the phone.
- The English README and Italian LEGGIMI include installation for supported
  desktop platforms, signature initialization and update instructions, a
  readiness check, and how to interpret incomplete coverage. Update privacy
  and antivirus capability descriptions to account for the new features.

## Disruptive ads and removal

- Ordinary in-app advertising, an ad SDK, an overlay permission or an unusual
  installer alone can never justify a removal recommendation. A finding needs
  concrete evidence tied to the app and version, such as a disruptive popup
  reliably attributed to it or a credible malware detection.
- The owner can start a short, read-only guided check from the computer while
  the popup is visible. Retain only the package, type of window and time from
  the Android observation. If multiple windows fit or the popup disappears,
  keep the result marked for review. When a browser notification originates
  from a known site, recommend reviewing the site's permission.
- A removal recommendation shows the affected app, exact package, installed
  version, supporting evidence, what uninstalling removes and whether it can
  be reversed. The owner approves a particular recommendation before the
  tool can apply it. Revalidate the device and app identity before removal.
  A different device, replaced app or updated version requires a fresh report
  and approval.
- Use the existing protected-package checks and journal. Preserve the current
  direct app management workflow and surface the result of each approved
  action.

## Optional DNS ad filtering

- Leave Android's DNS settings as found until the owner selects a provider and
  confirms a separate change. Offer the AdGuard Public DNS preset and a custom
  Private DNS hostname. The preview explains that the provider receives DNS
  queries and that filtering can affect app connectivity.
- Before changing anything, save the previous Private DNS mode and hostname on
  the computer. Show the prior values and Android Settings recovery steps in
  the preview so the owner can recover without a working DNS connection or USB.
- Verify actual name resolution from the phone after applying the setting. If
  the check fails or times out, restore the previous values over USB and verify
  the outcome. If USB is unavailable, preserve the recovery information and
  report that restoration is pending. A confirmed change has a journal entry
  and an explicit restore action.
- The guide explains that a DNS filter blocks domains. Ads delivered from a
  domain also used for desired content and traffic that bypasses Android's
  resolver can escape the filter.

## Release acceptance

| Scenario | Expected result |
| --- | --- |
| An app has a base APK and two splits, one of which is unreadable | The report marks coverage incomplete and identifies the missing split. A finding on another component remains visible. |
| ClamAV or its signatures are unavailable | Inventory is available and the report clearly says the antivirus scan did not run. |
| An app has an ad SDK or overlay permission as its only signal | No removal recommendation is created. |
| A popup can be attributed or remains ambiguous | A reliable observation is reported as evidence. An ambiguous observation stays for review. |
| An app changes version after approval, or a protected package is implicated | Uninstall is refused and the reason is shown. |
| The owner runs a scan without choosing DNS filtering | The existing DNS configuration is preserved. |
| The new provider cannot resolve names | Prior settings are restored over USB when possible. A disconnected phone has local recovery instructions. |
| The owner wants to undo a confirmed DNS change | The original mode and hostname can be restored and the outcome is reported. |

Use the existing CLI reports and expose new workflows to both Claude Code and
Codex. Keep the existing standard-library Python runtime, Android safeguards
and compatibility checks. Validate local scanner integration with safe test
fixtures. Verify APK coverage, guided popup attribution and DNS failure and
recovery on Android before release. Record which desktop setups and Android
variants were exercised.

## Follow-up

After evaluating the local scanner's APK coverage, consider optional online
reputation lookup by SHA-256. It requires explicit activation, queries existing
reports, uploads no APKs, and treats missing reports as unknown. Provider terms,
limits and useful coverage remain to be verified for this follow-up.

## Decisions and tickets

- [Glossary](../../../GLOSSARY.md)
- [ADR 0001](../../adr/0001-scan-apps-locally.md)
- [ADR 0002](../../adr/0002-make-dns-filtering-opt-in.md)
- [01 Local app security scan](issues/01-local-app-security-scan.md)
- [02 Guided popup attribution](issues/02-guided-popup-attribution.md)
- [03 Approved removal from a security report](issues/03-approved-removal.md)
- [04 Optional DNS ad filtering and recovery](issues/04-opt-in-dns-filtering.md)
- [05 Optional online hash reputation](issues/05-online-hash-reputation.md), deferred
