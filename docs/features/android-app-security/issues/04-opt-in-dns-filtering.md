# 04. Offer optional DNS ad filtering with recovery

## Outcome

The owner can choose a DNS ad filter explicitly and recover from a failed
provider or restore the original settings later.

## Acceptance criteria

- [ ] Scan and report workflows leave DNS settings as found. A separate
  confirmed action offers the AdGuard Public DNS preset and a custom hostname.
- [ ] The preview identifies the provider, DNS query disclosure, possible
  connectivity impact, current mode and hostname, and recovery steps from
  Android Settings. Save the original values locally before changing them.
- [ ] Verify actual name resolution from the phone. On failure or timeout,
  restore and verify the saved settings while connected by USB. If the device
  disconnects, preserve the original values and report recovery as pending.
- [ ] Journal successful changes with a restore action. Do not silently
  overwrite a newer manual DNS configuration using a stale recovery record.
- [ ] Exercise the read-only preview, provider failure, partial write,
  disconnection and restore paths. Verify DNS failure and recovery on Android.
  Update the English and Italian guidance with setup and filter limitations.

[Specification](../spec.md) · [DNS decision](../../../adr/0002-make-dns-filtering-opt-in.md)

## Dependencies

None.
