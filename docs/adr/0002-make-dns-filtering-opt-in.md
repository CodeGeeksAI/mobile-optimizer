# Make DNS filtering opt-in

[Ad filtering](../../GLOSSARY.md) uses Android Private DNS to block advertising
and tracking domains. A resolver or network failure can interrupt name
resolution across the phone. Keep the existing DNS settings by default and
require a separate, explicit choice of AdGuard Public DNS or a custom hostname
before applying a change. The app security scan leaves DNS settings untouched.

## Consequences

Save the device's previous Private DNS mode and hostname locally before
making the change. Verify name resolution from the phone after applying the
new setting. If verification fails or times out, restore the previous settings
while the USB connection is available and check the restore result. Show the
previous values and the Android Settings recovery steps in the preview so the
owner can recover even if the PC loses its USB connection. Keep a journal entry
for later restoration.
