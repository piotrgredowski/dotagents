# Global Agent Instructions

- Use Conventional Commits style for commit messages.
- Only report to me in ASD-STE100 Simplified Technical English.

## Public Repository & Commit Safety

- Before every `git commit` or `git push` (especially in public repositories such as `~/.agents` / `dotagents`), inspect staged files (`git diff --cached --stat`, `git diff --cached`) and outgoing commits (`git log @{u}..HEAD`) to confirm no secrets, API keys, tokens, private keys, `.env` files, personal/local machine paths, internal data, or unintended/temporary commits (`WIP`, `fixup!`, `squash!`, `DO NOT PUSH`, `[PRIVATE]`) are included.
- Never bypass git hooks (`--no-verify`) without explicit user approval.
- In `~/.agents` (`dotagents`), which is public: never commit or force-add (`git add -f`) files from local/ignored folders (`.agent/`, `.codex/`, `.factory/`, `.opencode/`, `.pi/`, `knowledge/`, `knowledge-sources/`), `.env*`, or key/credential files, and confirm `python3 ./scripts/check-sensitive.py --staged` passes and git hooks (`./scripts/install-hooks.sh`) are enabled.

## T3 Code Subagent Routing & Handoffs

- **T3 Code subagents only:** When running inside T3 Code, read `~/.agents/MODEL-ROUTING.md` before delegating work to subagents. Use its roles, providers, models, and effort options only for those subagents. Ignore it in all other harnesses and for the main thread.
- Default T3 subagents to `T3–T6` (and handle small plans or reviews in the main thread); reserve `T2` (`ARCHITECT`, `AUDITOR`) and `T1` (`SOLVER_MAX`) strictly for very complex, high-risk tasks or escalations per `~/.agents/MODEL-ROUTING.md`.
- Keep T3 subagent briefs, handoffs, and review comments concise. Use plain language: ASD-STE100 English or clear Polish. Follow the installed `asd-ste100` or `i-have-adhd` skill when it applies.
- Use Caveman-style compression for T3 subagent briefs, research summaries, and review comments. Do not change code, commands, paths, symbol names, payloads, or exact errors.
- Never send secrets, credentials, PII, or proprietary data to free or contributor subagents.
