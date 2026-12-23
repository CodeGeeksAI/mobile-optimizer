#!/usr/bin/env bash
# Prepare and push the release commit and its tag as a single transaction.
set -euo pipefail

version_output=$(mktemp)
validation_archive=$(mktemp)
trap 'rm -f "$version_output" "$validation_archive"' EXIT

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

for attempt in 1 2 3; do
  git fetch --tags origin refs/heads/main:refs/remotes/origin/main
  base=$(git rev-parse origin/main)
  git merge-base --is-ancestor "$MERGE_SHA" "$base"

  # A rerun after publication must use the tag already assigned to this PR.
  released=$(git log "$base" --first-parent --format=%H -1 \
    --grep="^Release-PR: #${PR_NUMBER}$" --grep="^chore(release): v" --all-match)
  if [[ -n "$released" ]]; then
    tag=$(git describe --exact-match --match 'v[0-9]*' "$released")
    printf 'new_version=%s\n' "${tag#v}" >> "$GITHUB_OUTPUT"
    exit 0
  fi

  git checkout --detach "$base"
  python3 .github/scripts/validate_plugin.py
  : > "$version_output"
  GITHUB_OUTPUT="$version_output" python3 .github/scripts/bump_version.py "$RELEASE_TYPE"
  previous_version=$(sed -n 's/^previous_version=//p' "$version_output")
  new_version=$(sed -n 's/^new_version=//p' "$version_output")
  tag="v$new_version"
  if ! git merge-base --is-ancestor "refs/tags/v$previous_version" "$base"; then
    echo "The previous plugin version must have a tag on main." >&2
    exit 1
  fi

  python3 .github/scripts/build_codex.py
  git add plugins/mobile-optimizer/.claude-plugin/plugin.json \
    plugins/mobile-optimizer/.codex-plugin/plugin.json \
    plugins/mobile-optimizer/codex-skills \
    desktop/package.json desktop/package-lock.json \
    desktop/src-tauri/Cargo.toml desktop/src-tauri/Cargo.lock
  git commit -m "chore(release): $tag [skip ci]" -m "Release-PR: #$PR_NUMBER"
  git tag -a "$tag" -m "Release $tag"
  python3 .github/scripts/package_release.py "$tag" "$validation_archive"

  if git push --atomic origin HEAD:refs/heads/main "refs/tags/$tag"; then
    printf 'new_version=%s\n' "$new_version" >> "$GITHUB_OUTPUT"
    exit 0
  fi

  git tag -d "$tag"
  git fetch origin refs/heads/main:refs/remotes/origin/main
  if [[ $(git rev-parse origin/main) == "$base" ]]; then
    exit 1
  fi
  echo "main advanced during release preparation (attempt $attempt)." >&2
done

echo "Could not publish after three attempts. Rerun the release workflow." >&2
exit 1
