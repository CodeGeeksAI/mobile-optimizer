# 16. Explain and confirm a single app reset

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#apps) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can clear an app's local data while understanding that the app stays installed and its old state cannot be restored.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Reset is irreversible and easily confused with clearing temporary caches.

## Acceptance criteria

- [ ] Show one app, exact package, profile, current data and cache estimates where available. Explain loss of local accounts, settings and offline content before the dedicated reset action.
- [ ] Keep reset distinct from cache trimming and uninstall. Recheck the reviewed device, current installation and protected-package rules before confirmation can take effect.
- [ ] Test unknown sizes, a protected app, changed phone or app, cancellation and refused reset. Journal the actual outcome and refresh the view without promising recovery or instant fresh Android accounting.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [14 Find large and unused apps in one list](14-app-inventory.md)
