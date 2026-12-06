# dotagents

A collection of **skills** (capabilities) for coding agents — such as [Pi](https://pi.dev), Codex, OpenCode, and others. The repository acts as a personal, shared catalog of skills: some hand-written, some synced from external sources on GitHub.

## What's in here

- `skills/` — the skills themselves. Each is a folder with a `SKILL.md` file (and optionally extra notes, e.g. `tests.md`, `mocking.md`). Examples:
  - `tdd` — test-driven development (red-green-refactor),
  - `diagnosing-bugs` — a diagnosis loop for hard bugs,
  - `oracle` — a second model acting as reviewer,
  - `grilling` — relentless interviews to stress-test plans/designs.
- `.skill-lock.json` — a lockfile describing which skills come from which repositories and at which version. This file drives the automatic sync.
- `scripts/update-skills.sh` — safely updates an isolated copy of the skills and lockfile, then replaces the tracked files only after a successful update.
- `scripts/check-sensitive.py` — scans staged files, commit messages, commits, and tracked files for secrets, personal paths, blocked files, and temporary commit markers (`WIP`, `fixup!`, `[PRIVATE]`, `DO NOT PUSH`).
- `scripts/githooks/` and `scripts/install-hooks.sh` — local `pre-commit`, `commit-msg`, and `pre-push` hooks wired via `core.hooksPath`.
- `.github/workflows/update-skills.yml` — a GitHub Actions workflow (daily) that runs the update script and opens a PR with the diff.
- `.github/workflows/sensitive-check.yml` — a GitHub Actions workflow that runs sensitive-data checks and tests on pushes and pull requests.
- `knowledge/` and `knowledge-sources/` — local knowledge stores (gitignored, never committed).

## How it works

1. Skills are described in `.skill-lock.json` with `source`, `sourceType`, and a folder hash.
2. The update script runs `npx skills update -g -y` against a temporary copy, fetches fresh versions from upstream, and replaces `skills/` and the lockfile only if the update completes without source-fetch errors.
3. A pull request (`update-skills`) shows what changed and lets you review it.
4. Custom skills are added manually to `skills/` (without a lockfile entry — those are not overwritten by automation).

## Quick start

```bash
# install local pre-commit, commit-msg, and pre-push safety hooks
./scripts/install-hooks.sh

# run sensitive data checks manually
python3 ./scripts/check-sensitive.py --staged
python3 ./scripts/check-sensitive.py --all

# update skills manually (locally)
./scripts/update-skills.sh
```

## Conventions

- Write skills following `skills/writing-great-skills/`.
- Commit messages follow `docs(skills): ...`, `feat(skills): ...`, `chore(skills): ...` (see `git log`).

## License

Personal collection; individual skills may carry their own licenses depending on their upstream source.
