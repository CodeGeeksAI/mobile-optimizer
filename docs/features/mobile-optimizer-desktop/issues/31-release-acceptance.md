# 31. Verify the release candidate on Mac and Android

**Status:** blocked

[Specification](../spec.md) · [User stories 1, 45, 46](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

A maintainer can determine whether the complete release candidate works on a real
Mac and Android phone and see exactly what remains unverified.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

This requires reconciling simulated evidence with hardware, account and distribution
results while protecting test data.

## Acceptance criteria

- [ ] Run the shared acceptance scenarios through the packaged desktop and both plugin
      hosts. Compare the selected identities, prompts for approval, outcomes and journal
      using invented data.
- [ ] On a real Mac and an authorized Android phone, use disposable files to check
      installation, connection guidance, large browsing, preview fidelity, copy, move,
      interrupted USB or NAS, deletion and recovery to both destinations. Do not use
      personal media.
- [ ] Exercise authorized provider setup, explicit billing choices and a request for
      each supported provider. Verify a local-only run and a disconnected profile.
      Record only redacted outcomes and distinguish provider limits from application
      failures.
- [ ] Record candidate tag, platform, architecture, phone model, OS versions, actual
      passes, failures and untested cases. Verify English and Italian guidance, light
      and dark views and parity with both hosts.
- [x] Do not claim acceptance from simulations or missing hardware. Block release
      readiness on required failures or unverified paths. This ticket records evidence
      without automatically publishing the release.

## Evidence

See the [acceptance record](../acceptance.md) for the development build,
simulated checks and the remaining tests. The packaged engine matches
the standalone CLI in the local scenarios. Live host, hardware and account
checks remain outstanding. Publication requires an accepted signed candidate.

## Blocked by

- [10 Play media and read PDFs on demand](10-media-viewers.md)
- [11 Open measured storage suggestions offline](11-local-suggestions.md)
- [14 Resume safely after USB or storage loss](14-resume.md)
- [17 Manage trash space and retention](17-retention.md)
- [19 Restore to the original phone](19-restore-phone.md)
- [24 Choose models and inspect AI usage](24-usage.md)
- [27 Review multiple operations without overlap](27-combined-plans.md)
- [28 Resume private conversations per phone](28-conversations.md)
- [30 Stage matching plugin and macOS artifacts](30-release.md)
