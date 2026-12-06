# Scan apps locally by default

The [app security scan](../../GLOSSARY.md) analyzes APKs locally so that the
owner can check apps without sharing what is installed on the phone. Online
reputation lookup requires explicit opt-in and sends only the SHA-256 hash of
each queried APK because a known hash can identify the exact APK. Treat a
missing reputation record as unknown and show the coverage of the local scan.

## Consequences

The first release uses a separately installed local scanner. The
[English README](../../README.md) and [Italian guide](../../LEGGIMI.md) must
cover installation on supported desktop platforms, initial signature setup,
on-demand signature updates, and how to verify that the scanner is ready.
Evaluate local APK coverage before adding online reputation lookups in a
later release.
