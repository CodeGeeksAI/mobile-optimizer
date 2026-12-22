# 15. Review and uninstall one app

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#apps) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can remove an installed app or remove access to a factory app from the primary profile after seeing the consequences.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Selecting a package by the wrong identity or profile can remove data permanently.

## Acceptance criteria

- [ ] Review one exact package with its name, package identifier, profile, removal effect, data loss and any tested-status warning. Do not select or uninstall automatically.
- [ ] Bind approval to the reviewed phone, Android user and installed app. Recheck identity, installation and protections immediately before execution. Refuse protected packages even when listed by a vendor.
- [ ] Distinguish a user-installed uninstall from primary-profile removal of a preinstalled app. Record verified outcomes and eligibility for restoring access in Activity without claiming user data recovery.
- [ ] Test a changed app version, a newly active keyboard or launcher, profile switch, Android refusal and dry run. Verify no mutation before explicit approval and no arbitrary command from the UI.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [14 Find large and unused apps in one list](14-app-inventory.md)
