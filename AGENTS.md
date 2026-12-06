# Global Agent Instructions

- Use Conventional Commits style for commit messages.
- Only report to me in ASD-STE100 Simplified Technical English.

## Public Repository & Commit Safety

- Before every `git commit` or `git push` (especially in public repositories such as `~/.agents` / `dotagents`), inspect staged files (`git diff --cached --stat`, `git diff --cached`) and outgoing commits (`git log @{u}..HEAD`) to confirm no secrets, API keys, tokens, private keys, `.env` files, personal/local machine paths, internal data, or unintended/temporary commits (`WIP`, `fixup!`, `squash!`, `DO NOT PUSH`, `[PRIVATE]`) are included.
- Never bypass git hooks (`--no-verify`) without explicit user approval.
- In `~/.agents` (`dotagents`), which is public: never commit or force-add (`git add -f`) files from local/ignored folders (`.agent/`, `.codex/`, `.factory/`, `.opencode/`, `.pi/`, `knowledge/`, `knowledge-sources/`), `.env*`, or key/credential files, and confirm `python3 ./scripts/check-sensitive.py --staged` passes and git hooks (`./scripts/install-hooks.sh`) are enabled.
