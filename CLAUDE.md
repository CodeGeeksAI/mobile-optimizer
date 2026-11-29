# mobile-optimizer

A Claude Code and Codex plugin that analyzes and optimizes a phone over adb. Android is the only platform today. This file is the contract for anyone, human or agent, who changes this repository. `AGENTS.md` is a link to it.

## Layout

| Path | What it holds |
| --- | --- |
| `plugins/mobile-optimizer/commands/` | The seven Claude Code commands. Source of truth for the workflows. |
| `plugins/mobile-optimizer/skills/mobile-optimizer/` | The shared rules (`SKILL.md`) and the setup guide the agent reads (`setup.md`). |
| `plugins/mobile-optimizer/codex-skills/` | Codex skills, **generated** by `.github/scripts/build_codex.py`. Never edit by hand. |
| `plugins/mobile-optimizer/scripts/mobile_optimizer.py` | Entry point of the command line tool. |
| `plugins/mobile-optimizer/scripts/mobopt/` | Platform-neutral code: CLI, report rendering, plans, journal, rule loading. |
| `plugins/mobile-optimizer/scripts/mobopt/android/` | Everything that talks to adb. A second platform gets a sibling package. |
| `plugins/mobile-optimizer/data/` | Rules as data: cleanup patterns, protected packages, one file per phone brand in `vendors/`. |
| `plugins/mobile-optimizer/tests/` | pytest suite, run against a simulated phone (`fakes.py`). |
| `.github/scripts/` | Build, validation and release scripts used by CI. |
| `README.md`, `LEGGIMI.md` | User documentation, English (official) and Italian. |

## Checks

```bash
make check      # lint, workflow lint, tests, validation: what CI runs
make test       # tests only
make codex      # regenerate codex-skills/ after editing a command or the skill
```

Run `make check` before every commit. After editing anything under `commands/` or `skills/`, run `make codex` and commit the regenerated files with the change.

## Safety invariants

These hold for every change. A pull request that weakens one must say so in its title.

1. **Dry run by default.** A command that changes the phone does nothing without `--confirm`. No command changes the phone as a side effect of reporting.
2. **Plans bind deletions.** `cleanup apply` and `offload run` act only on a plan file written earlier by a read-only step, and refuse a plan made for another device.
3. **Paths are checked in code.** Every removal goes through `files.remove_paths`, which refuses paths outside shared storage. Do not add a second way to delete.
4. **Media needs proof or an explicit request.** `offload` deletes a file only after a copy with the same SHA-256 exists. A cleanup group that holds media needs `--allow-media`.
5. **Protected packages are refused.** `apps.protected_reason` runs before any uninstall or data reset.
6. **Every applied change is journaled** through `runlog.record`, with its undo command when one exists.
7. **Nothing is written to the phone or to the working directory.** Plans, reports and the journal go under `~/.mobile-optimizer/`.
8. **No input events.** The tool never taps, swipes or unlocks the phone.

Each invariant has tests. A change to one of these behaviors changes its tests in the same pull request.

## Code rules

- The runtime scripts use the Python standard library only, and run on Python 3.10 and later. The only third-party dependency is pytest, declared in `plugins/mobile-optimizer/tests/run_tests.py`.
- Every command returns a `Report` (`mobopt/render.py`); the CLI prints it as Markdown or JSON. Do not print tables by hand.
- A user-facing failure raises `OptimizerError` with a message that says what to do. The CLI turns it into one `error:` line and exit code 2.
- Output of adb is parsed at the boundary, in the module that sends the command, into plain values. Parsers are tested against captured output in `tests/fixtures/`.
- Support for another phone brand is a JSON file in `data/vendors/`, named after the lowercase value of `ro.product.manufacturer`. Mark an entry `"verified": true` only after removing that package on a real device.
- The plugin text (commands, skill, script output) is English. The agent translates for the user.
- Test fixtures and documentation examples use invented data: no real serial numbers, file names or personal app lists.

## Documentation rules

- `README.md` is the official text; `LEGGIMI.md` is its Italian edition with the full command guide. A pull request that changes one changes the other.
- Both files must document exactly the commands in `commands/`. `validate_plugin.py` fails otherwise.
- Claims about cleaner apps and about what the plugin does must be checkable. No measured speed-up percentages, no "replaces every app".

## Releases

Merging a pull request into `main` with one of these labels releases a new version:

| Label | Bump |
| --- | --- |
| `major_release` | `MAJOR.0.0` |
| `minor_release` | `x.MINOR.0` |
| `patch_release` | `x.x.PATCH` |

The release workflow bumps both `plugin.json` files, regenerates the Codex skills, commits as `chore(release): vX.Y.Z [skip ci]`, tags, packages a validated archive and publishes a GitHub release. Do not edit the version by hand. Pull requests are squash-merged; the pull request title becomes the commit subject, so write it as a Conventional Commit.
