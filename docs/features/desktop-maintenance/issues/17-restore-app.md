# 17. Restore access to a removed factory app

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#activity-and-recovery) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

## What to build

An owner can restore eligible preinstalled app access directly from Activity without typing a command.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

Recovery must distinguish trusted app identity and current eligibility from old journal text.

## Acceptance criteria

- [ ] Offer a structured engine operation and desktop review only for a matching recorded profile removal. Confirm the original phone, Android user, package and available factory copy.
- [ ] Explain that access returns and deleted data stays lost. Preview first, obtain fresh confirmation and verify actual availability afterwards. Do not execute recorded command strings.
- [ ] Hide or refuse recovery for user-installed uninstalls, resets, another profile, unavailable factory copies or ambiguous legacy records. Handle an already restored app without repeating the action.
- [ ] Test forged journal text, changed device and repeated requests. Record the result in Activity and refresh Apps.

## Blocked by

- [15 Review and uninstall one app](15-app-removal.md)
