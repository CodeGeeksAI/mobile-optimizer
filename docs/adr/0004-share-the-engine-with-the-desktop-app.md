# Share the plugin engine with the desktop app

Build the macOS-first desktop app under `desktop/` in this repository with
Tauri 2, React and TypeScript. Use a Rust bridge to call the same Python engine
as the plugin so that both interfaces enforce the same transfer safeguards.
This adds a per-platform packaging step but keeps device operations in one
place. Introduce each new device capability in the plugin first, then
expose it in the desktop app as part of the same feature. The plugin
remains usable on its own.

## Consequences

The [desktop design](../desktop.md) covers guided setup and the boundary
between local operations and AI assistance. Keep desktop dependencies out
of the plugin runtime. Prepare separate builds for each target system and
test USB access on real hardware before claiming support.

For each shared feature, verify that the plugin and desktop app agree on
matching files, operation previews, required approvals and results. The
desktop can add visual controls and previews. Keep classification, planning
and execution in the plugin so both interfaces follow the same rules.

Version the plugin and desktop app together. Publish separate installable
artifacts from the same tag in one GitHub Release so that the desktop app
ships with the engine it was tested against. This ties release preparation
to builds for every supported desktop target.
