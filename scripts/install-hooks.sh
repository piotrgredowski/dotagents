#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

chmod +x \
  "$repo_root/scripts/check-sensitive.py" \
  "$repo_root/scripts/install-hooks.sh" \
  "$repo_root/scripts/githooks/pre-commit" \
  "$repo_root/scripts/githooks/commit-msg" \
  "$repo_root/scripts/githooks/pre-push"

git -C "$repo_root" config core.hooksPath scripts/githooks
echo "Configured core.hooksPath=$(git -C "$repo_root" config --local --get core.hooksPath)"
