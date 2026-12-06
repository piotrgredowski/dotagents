#!/usr/bin/env python3
"""Unit and git-hook integration tests for scripts/check-sensitive.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS_DIR = Path(__file__).resolve().parent
CHECK_SCRIPT = SCRIPTS_DIR / "check-sensitive.py"
HOOKS_DIR = SCRIPTS_DIR / "githooks"

spec = importlib.util.spec_from_file_location("check_sensitive", CHECK_SCRIPT)
assert spec and spec.loader
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)


def make_fake_secrets() -> dict[str, str]:
    """Build synthetic test secrets dynamically so no literal secrets live in this file."""
    return {
        "pem_header": "-----BEGIN " + "RSA PRIVATE KEY-----",
        "aws": "AKIA" + "IOSFODNN7EXAMPLE",
        "ghp": "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8S9",
        "github_pat": "github_pat_" + "11ABCDEFG_" + "0123456789abcdef0123456789abcdef",
        "openai": "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz012345",
        "anthropic": "sk-ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWxYz012345",
        "google": "AIza" + "SyA1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6Q",
        "slack_tok": "xoxb-" + "123456789012" + "-123456789012-AbCdEfGhIjKlMnOp",
        "slack_hook": (
            "https://hooks.slack.com/services/"
            + "T00000001/"
            + "B00000002/"
            + "AbCdEfGhIjKlMnOpQrSt1234"
        ),
        "jwt": (
            "eyJhbGciOiJIUzI1NiJ9."
            + "eyJzdWIiOiIxMjM0NTY3ODkwIn0."
            + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV"
        ),
        "url_creds": "https://" + "deploybot:" + "Tr0ub4dor&3RealPass@db.internal.example/prod",
        "hardcoded": 'api_key = "' + "9xK2mP7qR4tV8wZ1bN5cF3hJ6L0dS8yA" + '"',
        "home_mac": "/Users/" + "someone99/work/secret-repo",
        "home_linux": "/home/" + "customdev42/workspace",
    }


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=check,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


class BlockedPathTests(unittest.TestCase):
    def test_blocked_paths(self) -> None:
        blocked = [
            ".env",
            ".env.local",
            "sub/.env.production",
            ".pi/settings.json",
            ".agent/rules.md",
            "knowledge/notes.md",
            "knowledge-sources/repo/README.md",
            "keys/id_rsa",
            "certs/cert.pem",
            "config/secrets.json",
            "gcp/service-account-prod.json",
            "sub/.DS_Store",
            "app/debug.log",
            "db/local.sqlite3",
            "kube/my-kubeconfig.yaml",
        ]
        for path in blocked:
            with self.subTest(path=path):
                findings = cs.check_blocked_path(path)
                self.assertTrue(findings, f"Expected path to be blocked: {path}")

    def test_allowed_paths(self) -> None:
        allowed = [
            ".env.example",
            ".env.sample",
            ".github/workflows/sensitive-check.yml",
            ".gitignore",
            ".skill-lock.json",
            "skills/foo/SKILL.md",
            "scripts/check-sensitive.py",
        ]
        for path in allowed:
            with self.subTest(path=path):
                self.assertEqual(cs.check_blocked_path(path), [])


class ContentDetectionTests(unittest.TestCase):
    def test_detects_all_secret_types(self) -> None:
        secrets = make_fake_secrets()
        for name, sample in secrets.items():
            with self.subTest(secret=name):
                findings = cs.scan_text("sample.txt", f"line1\n{sample}\nline3\n", local_users=set())
                self.assertTrue(findings, f"Expected finding for {name}")
                joined = "\n".join(findings)
                self.assertNotIn(sample, joined, f"Raw secret leaked in output for {name}")

    def test_false_positive_regressions(self) -> None:
        safe_lines = [
            "https://learn.microsoft.com/en-us/dotnet/task-based-asynchronous-programming",
            "apiSecret: process.env.API_SECRET",
            "const accessToken = process.env.HEYGEN_ACCESS_TOKEN;",
            "const VENV = '/home/person/.venvs/hf/bin/python';",
            "new Image('file:/Users/me/Desktop/logo.png')",
            r'@"C:\Users\data\config.json"',
            "https://user:password@example.com/resource",
            'api_key = "your_api_key_placeholder_here_1234"',
            'access_token = "placeholder_value_only_no_secret"',
        ]
        for line in safe_lines:
            with self.subTest(line=line):
                self.assertEqual(cs.scan_text("safe.txt", line, local_users=set()), [])

    def test_flags_current_local_user_even_if_generic_like(self) -> None:
        text = "path = /Users/" + "customlocal/project\n"
        self.assertTrue(cs.scan_text("x.txt", text, local_users={"customlocal"}))
        # Even if a local user matched an allowlisted name (e.g. alice), local_users wins.
        self.assertTrue(cs.scan_text("x.txt", "path = /Users/alice/foo\n", local_users={"alice"}))

    def test_binary_blobs_skip_text_scans(self) -> None:
        secrets = make_fake_secrets()
        raw = b"\x89PNG\r\n\x1a\n\x00" + secrets["ghp"].encode("utf-8")
        self.assertEqual(cs.scan_blob("skills/demo/asset.png", raw), [])
        # Blocked path still fails even when binary.
        self.assertTrue(cs.scan_blob("certs/archive.p12", b"\x00\x01\x02"))


class CommitMessageTests(unittest.TestCase):
    def test_scissors_and_comments_stripped_in_commit_msg_hook(self) -> None:
        secrets = make_fake_secrets()
        raw = (
            "feat(security): add secret check\n"
            "\n"
            "# Please enter the commit message.\n"
            "# ------------------------ >8 ------------------------\n"
            "# Do not modify or remove the line above.\n"
            f"+{secrets['ghp']}\n"
            "+DO NOT COMMIT\n"
        )
        cleaned = cs.clean_commit_msg_for_hook(raw)
        self.assertEqual(cs.check_commit_message(cleaned, mode="commit-msg"), [])

    def test_commit_msg_markers_and_prose(self) -> None:
        self.assertEqual(
            cs.check_commit_message("feat(security): add secret check", mode="commit-msg"),
            [],
        )
        self.assertEqual(
            cs.check_commit_message("docs: explain private repo rules", mode="commit-msg"),
            [],
        )
        self.assertTrue(
            cs.check_commit_message("[PRIVATE] local experiment", mode="commit-msg")
        )
        self.assertTrue(
            cs.check_commit_message("chore: test\n\nDO NOT COMMIT", mode="commit-msg")
        )

    def test_push_markers(self) -> None:
        for bad in [
            "WIP: rough draft",
            "[WIP] test",
            "fixup! feat(skills): something",
            "squash! chore: cleanup",
            "feat: normal subject\n\nDO NOT PUSH",
            "[PRIVATE] notes",
        ]:
            with self.subTest(msg=bad):
                self.assertTrue(cs.check_commit_message(bad, mode="push"))
        self.assertEqual(
            cs.check_commit_message("feat(security): add secret check", mode="push"),
            [],
        )


class GitHookIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.remote = root / "remote.git"
        self.repo = root / "work"
        subprocess.run(["git", "init", "--bare", str(self.remote)], check=True, stdout=subprocess.PIPE)
        subprocess.run(["git", "init", "-b", "main", str(self.repo)], check=True, stdout=subprocess.PIPE)
        git(self.repo, "config", "user.name", "Test Runner")
        git(self.repo, "config", "user.email", "test-runner@example.invalid")
        git(self.repo, "config", "core.hooksPath", str(HOOKS_DIR))
        git(self.repo, "remote", "add", "origin", str(self.remote))

        (self.repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "-m", "chore: initial commit")
        git(self.repo, "push", "-u", "origin", "main")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_pre_commit_commit_msg_and_pre_push_hooks(self) -> None:
        secrets = make_fake_secrets()

        # 1. pre-commit blocks .env
        (self.repo / ".env").write_text("FOO=bar\n", encoding="utf-8")
        git(self.repo, "add", ".env")
        res = git(self.repo, "commit", "-m", "chore: add env", check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("blocked-env-file", res.stderr)
        git(self.repo, "reset", "-q")
        (self.repo / ".env").unlink()

        # 2. pre-commit blocks staged file with fake token
        (self.repo / "notes.txt").write_text(f"token={secrets['ghp']}\n", encoding="utf-8")
        git(self.repo, "add", "notes.txt")
        res = git(self.repo, "commit", "-m", "docs: add notes", check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("github-token", res.stderr)
        git(self.repo, "reset", "-q")
        (self.repo / "notes.txt").unlink()

        # 3. pre-commit passes clean file, commit-msg blocks [PRIVATE] and tokens
        (self.repo / "clean.txt").write_text("hello world\n", encoding="utf-8")
        git(self.repo, "add", "clean.txt")

        res = git(self.repo, "commit", "-m", "[PRIVATE] scratch", check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("forbidden-commit-marker", res.stderr)

        res = git(self.repo, "commit", "-m", f"docs: token {secrets['ghp']}", check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("github-token", res.stderr)

        res = git(self.repo, "commit", "-m", "feat: add clean file")
        self.assertEqual(res.returncode, 0)

        # 4. pre-push blocks WIP commit on a branch
        git(self.repo, "checkout", "-q", "-b", "feat/wip-branch")
        (self.repo / "wip.txt").write_text("work in progress\n", encoding="utf-8")
        git(self.repo, "add", "wip.txt")
        git(self.repo, "commit", "-m", "WIP: temporary commit")
        res = git(self.repo, "push", "origin", "feat/wip-branch", check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("forbidden-push-marker", res.stderr)

        # 5. pre-push blocks a --no-verify commit with a token even if later deleted
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "checkout", "-q", "-b", "feat/leaked-history")
        (self.repo / "leak.txt").write_text(f"key={secrets['aws']}\n", encoding="utf-8")
        git(self.repo, "add", "leak.txt")
        git(self.repo, "commit", "--no-verify", "-m", "feat: add config")
        (self.repo / "leak.txt").unlink()
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "chore: remove config")
        res = git(self.repo, "push", "origin", "feat/leaked-history", check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("aws-access-key", res.stderr)

        # 6. pre-push allows clean main commits
        git(self.repo, "checkout", "-q", "main")
        res = git(self.repo, "push", "origin", "main", check=False)
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
