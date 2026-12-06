# 02. Attribute a visible popup with a guided check

## Outcome

When a disruptive ad appears, the owner can initiate a brief observation from
the PC and see whether Android supplies enough evidence to identify its source.

## Acceptance criteria

- [ ] The owner initiates the check while the popup is visible. The phone
  remains in read-only mode and the observation is bounded in time.
- [ ] The report keeps only package, window type and time from the observation.
  It reports reliable attribution as evidence associated with the installed
  app. The foreground package or an overlay permission alone is insufficient.
- [ ] If the popup disappears, the device lacks usable window data, or several
  plausible windows remain, the incident is marked for review.
- [ ] Guide the owner to check the posting app for notification-style ads. If
  the source is a known site using a browser notification, show how to review
  the site's notification permission.
- [ ] Use fixture cases for a visible overlay, a different foreground app and
  ambiguous or missing data. Verify guided attribution on Android.

[Specification](../spec.md)

## Dependencies

- [01 Local app security scan](01-local-app-security-scan.md)
