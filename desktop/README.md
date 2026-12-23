# Mobile Optimizer desktop development

[Italiano](LEGGIMI.md) · [User guide](../docs/desktop/user-guide.md) · [Release procedure](../docs/releasing.md)

## Build and smoke-test the macOS app

Use an Apple Silicon Mac with a graphical session, Xcode Command Line Tools, Node.js 22.12+ with npm and Python 3.10+. Make reuses Rust with Cargo and rustfmt. When Cargo is missing, setup verifies the [rustup](https://rustup.rs/) installer and downloads a local toolchain under `desktop/src-tauri/target/tools`. Only `clean-all` removes it. For plugin checks install uv, pre-commit and Docker. Run all commands below from the repository root.

```sh
make desktop-build
make desktop-open
```

Open **dist/Mobile Optimizer.app** in Finder. The first command runs npm ci, builds the frontend and locked Rust application, packages the engine and launches an isolated smoke test before exporting the app. Quit any earlier copy before opening the new one. The build downloads locked dependencies and a [pinned CPython archive](https://github.com/astral-sh/python-build-standalone/releases/tag/20261110) verified with SHA-256. A plain Tauri build omits the packaged engine.

| Command | Result |
| --- | --- |
| `make desktop-setup` | Install the locked frontend dependencies with npm ci |
| `make desktop-dev` | Install dependencies and start the native window with hot reload |
| `make desktop-check` | After setup, run UI tests, type checking, Vite, rustfmt and Rust tests |
| `make desktop-package` | Rebuild, export the app and check the extracted ZIP and checksum |
| `make check-all` | Run plugin, workflow, desktop and packaging checks |
| `make desktop-clean` | Remove debug output and local test caches, keeping the release and exports |
| `make clean-all` | Remove project dependencies, build output, exports and caches. Back up any files you placed in dist first |

The ZIP is **dist/Mobile-Optimizer-macOS-arm64.zip**. Local **dist/SHA256SUMS** covers that ZIP. The release workflow also includes the plugin archive. The internal bundle stays at `desktop/src-tauri/target/release/bundle/macos/Mobile Optimizer.app`. Never distribute a bundle from the debug directory. Cleaning leaves user profiles, journals and managed trash alone.

## Follow one request through the code

```text
React controls or interpreted request
  → typed action and visible review
  → Tauri command
  → shared Python engine → ADB → Android
  ← structured report and local journal
```

| Path relative to the repository | Responsibility |
| --- | --- |
| `desktop/src/App.tsx`, `Settings.tsx`, `i18n.ts` | Navigation, active phone and bilingual controls |
| `desktop/src/Transfer.tsx`, `transferBridge.ts` | Review a selection and relay a confirmed transfer |
| `desktop/src-tauri/src/lib.rs`, `engine.rs` | Register specific native commands, select the engine and launch Python |
| `plugins/mobile-optimizer/scripts/mobopt/` | Shared selection, plans, Android operations, verification and journal |
| `plugins/mobile-optimizer/data/` | Cleanup and vendor rules |
| `desktop/src-tauri/src/updates.rs` | Contact GitHub only on request and open a version-specific page or ZIP |
| `desktop/package_macos.py`, `smoke_macos.py` | Assemble and test the relocated bundle |
| `.github/scripts/release_assets.py` | Export, archive, validate and publish matched assets |

Debug uses the checkout under `plugins/mobile-optimizer`. Release uses `Contents/Resources/engine` with its interpreter, rules and licenses. ADB remains a separate opt-in installation subject to Google's terms. The Vite server alone cannot run native commands.

Implement new device behavior in the plugin first. Expose a narrow native command and return a structured report. The assistant may interpret a request. Keep approvals, file checks and device actions in the shared engine. See [ADR 0004](../docs/adr/0004-share-the-engine-with-the-desktop-app.md).

## Verification and troubleshooting

After a build, run `python3 -B desktop/compare_engines.py` for parity with simulated ADB. Run `python3 desktop/smoke_macos.py` to retest the internal bundle under a path containing spaces, with isolated state and no system Python on PATH. The smoke test needs a graphical Mac session.

If the engine is missing, rebuild with the Makefile. If a Python archive fails verification, retry the download and investigate a repeated mismatch. Do not edit the digest to silence it. If GitHub cannot be reached, local phone actions remain available. Record physical tests separately in the [release checklist](../docs/desktop/release-1.0.md).
