# 03. Apply an approved removal from a security report

## Outcome

The owner can make an informed decision about each implicated app and apply a
removal only to the app they approved.

## Acceptance criteria

- [ ] Give a removal recommendation only for concrete evidence tied to the app
  and version. Name the app, package, version, evidence, data impact and
  reversibility. Weak or ambiguous evidence remains for review.
- [ ] A read-only report never changes the phone. The apply path accepts only
  a specific approved recommendation and checks that the current device and
  app still match the report. An updated or replaced app requires a fresh
  report and approval.
- [ ] Enforce the existing protected-package checks even for reported malware.
  Apply through the existing guarded uninstall logic and journal the result.
- [ ] Check the end-to-end approval path, a wrong device, stale app identity,
  protected packages and the existing direct app-management behavior.

[Specification](../spec.md)

## Dependencies

- [01 Local app security scan](01-local-app-security-scan.md)
- [02 Guided popup attribution](02-guided-popup-attribution.md)
