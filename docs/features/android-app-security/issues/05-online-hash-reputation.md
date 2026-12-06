# 05. Add optional online APK reputation by hash

Deferred until after the first release and evaluation of local APK coverage.

## Outcome

An owner who explicitly enables the lookup can add existing reputation reports
to the local scan in cases where a remote lookup provides useful evidence.

## Acceptance criteria

- [ ] Verify that the chosen provider's terms permit the integration and that
  Android APK coverage and request limits make it useful.
- [ ] Explain which fingerprints the provider receives and obtain opt-in before
  sending them. Look up SHA-256 hashes only. Keep APKs, package lists and other
  device data local.
- [ ] Link each result to the exact APK, including split components. Show the
  source and date when available. Distinguish an unknown hash, quota errors and
  provider unavailability from a report with no detection.
- [ ] Keep local scan results available when the lookup is disabled or fails.
  Update privacy and configuration documentation in both languages before
  release.

[Specification](../spec.md) · [Local-first decision](../../../adr/0001-scan-apps-locally.md)

## Dependencies

- [01 Local app security scan](01-local-app-security-scan.md) and the first release APK coverage evaluation.
