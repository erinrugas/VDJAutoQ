#!/usr/bin/env bash
# Run once after the initial push to a new repository. No tokens are stored.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
command -v gh >/dev/null || { echo 'Install GitHub CLI (gh) and run gh auth login.' >&2; exit 1; }
gh auth status
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
[[ -n "$repo" ]] || { echo 'Cannot resolve repository from git remote.' >&2; exit 1; }
printf 'Enable Protect main on %s? This requires PRs and passing unit checks for future main changes. [y/N] ' "$repo"
read -r answer
[[ "$answer" == y || "$answer" == Y ]] || exit 0
# Avoid silently replacing any pre-existing policy.
existing=$(gh api --paginate "repos/$repo/rulesets" --jq '.[] | select(.name == "Protect main") | .id')
if [[ -n "$existing" ]]; then
  echo "Protect main already exists (ID: $existing). Verify its active status and rules in GitHub Settings. No changes made."
  exit 0
fi
gh api --method POST "repos/$repo/rulesets" --input .github/protect-main.json --jq '{id,name,enforcement}'
echo "Review the active ruleset: https://github.com/$repo/settings/rules"
