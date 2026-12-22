# 16. Explain and confirm a single app reset

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#apps) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can clear an app's local data while understanding that the app stays installed and its old state cannot be restored.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Reset is irreversible and easily confused with clearing temporary caches.

## Acceptance criteria

- [x] Show one app, exact package, profile, current data and cache estimates where available. Explain loss of local accounts, settings and offline content before the dedicated reset action.
- [x] Keep reset distinct from cache trimming and uninstall. Recheck the reviewed device, current installation and protected-package rules before confirmation can take effect.
- [x] Test unknown sizes, a protected app, changed phone or app, cancellation and refused reset. Journal the actual outcome and refresh the view without promising recovery or instant fresh Android accounting.

## Verification

- 91 focused Python tests passed on synthetic data. They cover one-use
  review, cross-action refusal, phone and installation changes, protections,
  unavailable and changed estimates, Android refusal and disconnection.
- Both Rust checks passed, including a simulated ADB reset through the
  plugin, typed estimates, action validation and rejection of replay.
- TypeScript and 12 Apps and Activity tests passed. English and Italian
  keyboard reviews covered both themes, cancellation, separate approvals,
  refreshed inventory and irreversible results with no recovery option.
- `apps clear-data PACKAGE --review TOKEN --confirm` uses the reset preview.
  Repeating with only `--confirm` requires the latest matching review.
  A successful reset records Android's acknowledgement. Cached sizes do
  not establish reclaimed space. Physical testing remains in ticket 31.

An integrated Chrome smoke check at 900 × 600 in both languages and themes
exercised a separate data reset review after leaving the uninstall preview with simulated data.

## Blocked by

- [08 Use compact reviews for deletion and recovery](08-change-review.md)
- [14 Find large and unused apps in one list](14-app-inventory.md)
