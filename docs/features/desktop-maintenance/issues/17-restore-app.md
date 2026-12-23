# 17. Restore access to a removed factory app

**Status:** done

[Specification](../spec.md) · [Requirements](../spec.md#activity-and-recovery) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can restore eligible preinstalled app access directly from Activity without typing a command.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Recovery must distinguish trusted app identity and current eligibility from old journal text.

## Acceptance criteria

- [x] Offer a structured engine operation and desktop review only for a matching recorded profile removal. Confirm the original phone, Android user, package and available factory copy.
- [x] Explain that access returns and deleted data stays lost. Preview first, obtain fresh confirmation and verify actual availability afterwards. Do not execute recorded command strings.
- [x] Hide or refuse recovery for user-installed uninstalls, resets, another profile, unavailable factory copies or ambiguous legacy records. Handle an already restored app without repeating the action.
- [x] Test forged journal text, changed device and repeated requests. Record the result in Activity and refresh Apps.

## Verification

- 96 focused Python tests passed with simulated phones. Coverage includes
  forged text and altered structured records, legacy data, changed profiles,
  phones and factory identity, repeated reviews and unverified outcomes.
- The Rust scope check and native bridge integration passed. Simulated ADB
  exercised removal, scoped Activity lookup, restoration and replay refusal.
- TypeScript and 16 Apps and Activity tests passed. English and Italian
  keyboard flows covered both themes, cancellation, offline activity,
  existing access and refresh of both views.
- `apps restore-access RECORD` checks the local removal receipt and the
  original factory app. Only the matching `--review TOKEN --confirm` can
  restore access. Android must report the app installed and enabled for
  user 0. Lost data stays lost. Hardware checks remain in ticket 31.

An integrated Chrome smoke check at 900 × 600 in both languages and themes
opened the factory app access review from Activity with simulated data.

## Blocked by

- [15 Review and uninstall one app](15-app-removal.md)
