# 15. Review and uninstall one app

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#apps) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can remove an installed app or remove access to a factory app from the primary profile after seeing the consequences.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Selecting a package by the wrong identity or profile can remove data permanently.

## Acceptance criteria

- [x] Review one exact package with its name, package identifier, profile, removal effect, data loss and any tested-status warning. Do not select or uninstall automatically.
- [x] Bind approval to the reviewed phone, Android user and installed app. Recheck identity, installation and protections immediately before execution. Refuse protected packages even when listed by a vendor.
- [x] Distinguish a user-installed uninstall from primary-profile removal of a preinstalled app. Record verified outcomes and eligibility for restoring access in Activity without claiming user data recovery.
- [x] Test a changed app version, a newly active keyboard or launcher, profile switch, Android refusal and dry run. Verify no mutation before explicit approval and no arbitrary command from the UI.

## Verification

- 80 focused Python tests passed across app inventory, removal, Activity,
  changes and the existing report-based security workflow. Simulated
  changes to phone, profile, package, version, APK location, keyboard or
  launcher blocked removal. Refusals and inconclusive results were
  journaled separately from verified removal.
- Two Rust checks passed. The native bridge exercised the plugin with
  simulated ADB, checked target identity and refused replay. The named
  commands reject command text and option injection.
- TypeScript and nine Apps and Activity tests passed. English/light and
  Italian/dark cases covered keyboard review, cancellation, individual
  approval, refreshed inventory and the access-only recovery warning.
- The CLI accepts `apps uninstall PACKAGE --review TOKEN --confirm` after
  preview. Repeating the original command with just `--confirm` still
  requires its matching latest review. Physical checks remain in ticket 31.

An integrated Chrome smoke check opened the app removal review at
900 × 600 with a simulated bridge in both languages and both themes.
The check stopped at the confirmation screen.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [14 Find large and unused apps in one list](14-app-inventory.md)
