# 01. Report a local Android app security scan

## Outcome

The owner can scan their personal-profile apps from the computer and see which
installed packages and APK components were actually checked.

## Acceptance criteria

- [ ] The feature is reachable through the CLI and the workflows for both hosts.
- [ ] Inventory includes installed package identity and version. The scan covers
  accessible base and split APKs. An inaccessible component is reported.
- [ ] ClamAV evaluates local, transient APK copies without changing the phone.
  The report shows signature date when available, actual coverage, gaps and
  findings. A skipped or failed scan never appears as no detection.
- [ ] Missing scanner or signatures preserve the inventory and provide setup
  guidance. Signature initialization and updates are possible separately from
  the normal scan.
- [ ] README and LEGGIMI include installation, initial signatures, updates,
  readiness checks, supported desktop environments and result interpretation.
- [ ] Safe fixtures cover detection, no detection, a failed scanner and an
  unreadable split. Confirm the scanner path and document coverage on Android.

[Specification](../spec.md) · [Local-first decision](../../../adr/0001-scan-apps-locally.md)

## Dependencies

None.
