# Running Mobile Optimizer on macOS

Use a Mac with the Command Line Tools for Xcode, stable Rust with Cargo and
rustfmt, Node.js 22.12 or later with npm, and Python 3.10 or later. These
are development prerequisites. The standalone plugin still runs without
Rust or Node.js.

From the repository root, install the locked frontend dependencies and launch
the native window.

```sh
cd desktop
npm ci
npm run tauri dev
```

The window runs the connection check automatically. Connect a test phone
using a data cable to check the live result. No AI account is needed for
Overview. The web development server alone cannot run native commands.

## Verification

Run the following from the repository root after installing the dependencies.

```sh
make check
make desktop-check
```

The first command checks the plugin, workflow definitions, documentation
and generated skills. The second runs the UI tests, builds the frontend,
checks Rust formatting and tests the native bridge. Each bridge test can
launch several Python processes for the plugin and simulated ADB. Run
two tests at a time to bound simultaneous child processes. Use simulated devices
in automated checks. Keep release acceptance with a real device separate
and record the [results required for release](../docs/features/mobile-optimizer-desktop/issues/31-release-acceptance.md).

The Claude command sources and shared skill define the instructions used by
both hosts. After editing them run `make codex` and `make validate`. Keep
device operations in the Python engine. Expose a specific native command
for each supported interaction and translate the result in the UI.

## Build and smoke-test the macOS app

On Apple Silicon, after `npm ci`, run this from `desktop/`.

```sh
npm run package:mac
```

Open `src-tauri/target/release/bundle/macos/Mobile Optimizer.app` in Finder.
This command builds the UI and Rust bridge with the lockfiles, adds the
engine and JSON rules, then signs the interpreter and app ad hoc. Running
the Tauri bundler alone leaves out the engine. This development build
cannot be distributed as a verified release.

The build downloads the pinned [standalone CPython distribution](https://github.com/astral-sh/python-build-standalone/releases/tag/20261110)
and verifies its SHA-256 before extraction. It includes the [Python license](https://docs.python.org/3.13/license.html)
and the supplied library notices under `Contents/Resources/engine/licenses`.
The plugin keeps its own Python 3.10+ requirements. Google Platform-Tools
are excluded. The app checks for ADB and asks the owner to review the
[Android SDK terms](https://developer.android.com/studio/terms) before
downloading the verified archive into their local optimizer folder.

To repeat the smoke test, run `python3 smoke_macos.py`. It copies the app
to a temporary path with spaces, empties PATH and isolates optimizer data.
It checks the runtime, rules, missing ADB and the consent preview, then
starts the app and waits for the bridge to reach a simulated ADB. No phone
or provider account is used. This requires a macOS GUI session.

The automated test covers arm64 on a development Mac. Before release, test
the [distribution build](../docs/releasing.md) on a clean Apple Silicon Mac
without developer tools or Python. Extract the ZIP, drag the app into
Applications, launch it from Finder, decline setup once, then approve it
and reopen the app. Check the guidance both without and with ADB and record
Gatekeeper, architecture, OS and connection results in release acceptance.
Intel builds are outside this target.
