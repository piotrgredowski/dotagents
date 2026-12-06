#!/usr/bin/env python3
"""Scan staged files, commit messages, commits, and tracked files for secrets and local data."""

from __future__ import annotations

import argparse
from collections import Counter
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Iterable


BINARY_EXTENSIONS = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".mp3",
        ".wav",
        ".mp4",
        ".woff",
        ".woff2",
        ".ttf",
        ".otf",
        ".pdf",
        ".zip",
        ".gz",
        ".tar",
    }
)

ALLOWED_ENV_FILES = frozenset(
    {
        ".env.example",
        ".env.sample",
        ".env.template",
        ".env.dist",
        ".env.schema",
    }
)

BLOCKED_LOCAL_DIRS = frozenset({"knowledge", "knowledge-sources"})

BLOCKED_SENSITIVE_FILES = frozenset(
    {
        ".netrc",
        ".npmrc",
        ".pypirc",
        ".pgpass",
        ".dockercfg",
        ".htpasswd",
        "id_rsa",
        "id_ed25519",
        "id_ecdsa",
        "id_dsa",
        "auth.json",
        "credentials.json",
        "secrets.json",
        "secrets.yaml",
        "secrets.yml",
        "secrets.toml",
        "token.json",
        "kubeconfig",
        ".ds_store",
    }
)

BLOCKED_SENSITIVE_EXTENSIONS = frozenset(
    {
        ".pem",
        ".key",
        ".p12",
        ".pfx",
        ".jks",
        ".keystore",
        ".kdbx",
        ".ppk",
        ".ovpn",
        ".sqlite",
        ".sqlite3",
        ".db",
        ".log",
    }
)

SERVICE_ACCOUNT_RE = re.compile(r"^service[-_]?account.*\.json$")

HOME_PLACEHOLDER_USERS = frozenset(
    {
        "me",
        "user",
        "username",
        "you",
        "yourname",
        "your-name",
        "person",
        "u",
        "gone",
        "other",
        "shared",
        "data",
        "alice",
        "bob",
        "jane",
        "john",
        "dev",
        "app",
        "node",
        "ubuntu",
        "runner",
        "root",
        "admin",
        "example",
        "test",
        "foo",
        "bar",
        "name",
        "home",
    }
)

SYSTEM_GENERIC_USERS = frozenset({"runner", "root", "ubuntu", "nobody", "user", "me"})

URL_CRED_EXACT_RE = re.compile(
    r"(?i)(?:^|[^a-z0-9])(?:user|username|pass|password|token|secret)(?:[^a-z0-9]|$)"
)
URL_CRED_SUBSTRING_TERMS = ("example", "changeme", "your_", "<", "${", "$")

ENV_LOOKUP_PREFIXES = (
    "process.env",
    "os.environ",
    "os.getenv",
    "env.",
    "deno.env",
    "import.meta.env",
    "secrets.",
    "github.",
    "$",
    "<",
    "http://",
    "https://",
)

SECRET_PLACEHOLDER_SUBSTRINGS = (
    "example",
    "placeholder",
    "your_",
    "your-",
    "dummy",
    "fake",
    "sample",
    "changeme",
    "replace",
    "redacted",
    "xxxx",
    "00000000",
    "12345678",
)

DIRECT_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private-key", re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA|AIDA|AROA|ANPA|ANVA|APKA)[0-9A-Z]{16}\b")),
    (
        "github-token",
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{22,}\b"),
    ),
    (
        "openai-anthropic-key",
        re.compile(
            r"\bsk-(?:proj|svcacct|admin|ant-api\d+)-[A-Za-z0-9_-]{20,}\b|\bsk-[A-Za-z0-9]{32,}\b"
        ),
    ),
    ("stripe-live-key", re.compile(r"\b(?:sk|rk)_live_[0-9a-zA-Z]{24,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[0-9]{10,}-[0-9A-Za-z-]{10,}\b")),
    (
        "slack-webhook",
        re.compile(r"https://hooks\.slack\.com/services/T[A-Z0-9]{6,}/B[A-Z0-9]{6,}/[A-Za-z0-9]{16,}"),
    ),
    (
        "discord-webhook",
        re.compile(
            r"https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/[0-9]{17,20}/[A-Za-z0-9_-]{60,}"
        ),
    ),
    ("gitlab-token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("npm-token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("pypi-token", re.compile(r"\bpypi-[A-Za-z0-9_-]{40,}\b")),
    ("hf-token", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b")),
    ("sendgrid-key", re.compile(r"\bSG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}\b")),
    ("groq-key", re.compile(r"\bgsk_[A-Za-z0-9]{48,}\b")),
    ("perplexity-key", re.compile(r"\bpplx-[A-Za-z0-9]{40,}\b")),
    ("xai-key", re.compile(r"\bxai-[A-Za-z0-9]{40,}\b")),
    ("linear-key", re.compile(r"\blin_api_[A-Za-z0-9]{32,}\b")),
    ("jwt-token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
]

URL_CRED_RE = re.compile(r"https?://([^\s:/@\"'`<>]+):([^\s/@\"'`<>]{6,})@([^\s/\"'`<>]+)")
HARDCODED_SECRET_RE = re.compile(
    r"(?i)\b(?:api[_-]?key|api[_-]?secret|access[_-]?token|auth[_-]?token|secret[_-]?key|"
    r"client[_-]?secret|private[_-]?key|db[_-]?password|database[_-]?url|bearer[_-]?token|"
    r"signing[_-]?secret|webhook[_-]?secret)\s*[:=]\s*[\"']?([A-Za-z0-9/+_.=-]{20,})[\"']?"
)
HOME_PATH_RE = re.compile(r"(?:/Users/|/home/|C:\\Users\\)([A-Za-z0-9._-]+)")

SCISSORS_RE = re.compile(r"^# -+ >8 -+$")
COMMIT_MSG_LINE_MARKER_RE = re.compile(r"(?i)\b(?:do\s+not\s+commit|nocommit|no-commit)\b")
COMMIT_MSG_SUBJECT_MARKER_RE = re.compile(
    r"(?i)\[(?:private|secret|local|internal|do\s+not\s+commit|do\s+not\s+push)\]"
)
PUSH_SUBJECT_MARKER_RE = re.compile(
    r"(?i)^(?:wip\b|\[wip\]|fixup!|squash!|amend!|tmp\b|temp\b|"
    r"\[private\]|\[secret\]|\[local\]|\[internal\]|\[do\s+not\s+push\]|\[do\s+not\s+commit\])"
)
PUSH_LINE_MARKER_RE = re.compile(
    r"(?i)\b(?:do\s+not\s+push|do\s+not\s+commit|nopush|nocommit|no-push|no-commit)\b"
)

ZERO_SHA = "0" * 40


def redact(value: str) -> str:
    """Return a redacted preview that never leaks full secrets."""
    if len(value) > 10:
        return f"{value[:4]}...{value[-4:]}"
    return f"{value[:2]}***"


def shannon_entropy(text: str) -> float:
    """Compute Shannon entropy in bits per character."""
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def get_local_users() -> set[str]:
    """Collect current local OS user names to catch personal paths reliably."""
    candidates = {Path.home().name, os.environ.get("USER", "")}
    return {
        name.strip().lower()
        for name in candidates
        if name and name.strip() and name.strip().lower() not in SYSTEM_GENERIC_USERS
    }


def is_binary_blob(path: str, raw: bytes) -> bool:
    """Return True if path extension or null-byte check indicates binary data."""
    if Path(path).suffix.lower() in BINARY_EXTENSIONS:
        return True
    return b"\x00" in raw[:8192]


def check_blocked_path(rel_path: str) -> list[tuple[str, str]]:
    """Return path-level policy violations for a relative repo path."""
    norm = rel_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.lstrip("/")
    parts = [p for p in norm.split("/") if p]
    if not parts:
        return []

    findings: list[tuple[str, str]] = []
    if len(parts) > 1 and parts[0].startswith(".") and parts[0] != ".github":
        findings.append(("blocked-dot-dir", norm))
    if parts[0] in BLOCKED_LOCAL_DIRS:
        findings.append(("blocked-local-dir", norm))

    base = parts[-1].lower()
    if (base == ".env" or base.startswith(".env.")) and base not in ALLOWED_ENV_FILES:
        findings.append(("blocked-env-file", norm))

    if (
        base in BLOCKED_SENSITIVE_FILES
        or SERVICE_ACCOUNT_RE.match(base)
        or "kubeconfig" in base
    ):
        findings.append(("blocked-sensitive-file", norm))

    suffix = Path(base).suffix.lower()
    if suffix in BLOCKED_SENSITIVE_EXTENSIONS:
        findings.append(("blocked-sensitive-ext", norm))

    return findings


def _is_placeholder_url_cred(user: str, password: str) -> bool:
    for part in (user, password):
        low = part.lower()
        if URL_CRED_EXACT_RE.search(low) or any(t in low for t in URL_CRED_SUBSTRING_TERMS):
            return True
    return False


def _is_placeholder_or_low_entropy_secret(val: str) -> bool:
    lower = val.lower()
    if any(lower.startswith(prefix) for prefix in ENV_LOOKUP_PREFIXES):
        return True
    if any(sub in lower for sub in SECRET_PLACEHOLDER_SUBSTRINGS):
        return True
    if shannon_entropy(val) < 3.0:
        return True
    has_digit = any(ch.isdigit() for ch in val)
    has_lower = any(ch.islower() for ch in val)
    has_upper = any(ch.isupper() for ch in val)
    if not has_digit and not (has_lower and has_upper):
        return True
    return False


def scan_text(
    location: str,
    text: str,
    local_users: set[str] | None = None,
) -> list[str]:
    """Scan text lines for secrets, embedded credentials, and personal paths."""
    if local_users is None:
        local_users = get_local_users()

    findings: list[str] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        for rule, rx in DIRECT_SECRET_PATTERNS:
            for match in rx.finditer(line):
                findings.append(f"{location}:{line_no}: [{rule}] {redact(match.group(0))}")

        for match in URL_CRED_RE.finditer(line):
            user, password, _host = match.group(1), match.group(2), match.group(3)
            if not _is_placeholder_url_cred(user, password):
                findings.append(
                    f"{location}:{line_no}: [url-credentials] {redact(match.group(0))}"
                )

        for match in HARDCODED_SECRET_RE.finditer(line):
            val = match.group(1)
            if not _is_placeholder_or_low_entropy_secret(val):
                findings.append(f"{location}:{line_no}: [hardcoded-secret] {redact(val)}")

        for match in HOME_PATH_RE.finditer(line):
            username = match.group(1).lower()
            if username in local_users or username not in HOME_PLACEHOLDER_USERS:
                findings.append(
                    f"{location}:{line_no}: [personal-home-path] {redact(match.group(0))}"
                )

    return findings


def scan_blob(rel_path: str, raw: bytes, label: str | None = None) -> list[str]:
    """Run path and content checks on a single file blob."""
    loc = label or rel_path
    findings = [f"{loc}: [{rule}] {detail}" for rule, detail in check_blocked_path(rel_path)]
    if is_binary_blob(rel_path, raw):
        return findings
    text = raw.decode("utf-8", errors="replace")
    findings.extend(scan_text(loc, text))
    return findings


def clean_commit_msg_for_hook(raw_text: str) -> str:
    """Strip git scissors diff and comment lines from a commit-msg buffer."""
    lines: list[str] = []
    for line in raw_text.splitlines():
        if SCISSORS_RE.match(line):
            break
        if line.startswith("#"):
            continue
        lines.append(line)
    return "\n".join(lines)


def check_commit_message(text: str, mode: str, label: str = "commit-msg") -> list[str]:
    """Validate commit message text for secrets and forbidden commit/push markers."""
    findings = scan_text(label, text)
    lines = text.splitlines()
    subject = next((ln.strip() for ln in lines if ln.strip()), "")

    if mode == "commit-msg":
        if subject and COMMIT_MSG_SUBJECT_MARKER_RE.search(subject):
            findings.append(f"{label}: [forbidden-commit-marker] {redact(subject)}")
        for line_no, line in enumerate(lines, 1):
            m = COMMIT_MSG_LINE_MARKER_RE.search(line)
            if m:
                findings.append(
                    f"{label}:{line_no}: [forbidden-commit-marker] {redact(m.group(0))}"
                )
    elif mode == "push":
        if subject and PUSH_SUBJECT_MARKER_RE.search(subject):
            findings.append(f"{label}: [forbidden-push-marker] {redact(subject)}")
        for line_no, line in enumerate(lines, 1):
            m = PUSH_LINE_MARKER_RE.search(line)
            if m:
                findings.append(
                    f"{label}:{line_no}: [forbidden-push-marker] {redact(m.group(0))}"
                )
    return findings


def run_git(repo: Path, args: list[str], binary: bool = False) -> bytes | str:
    """Run a git command inside repo and raise CalledProcessError on failure."""
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return res.stdout if binary else res.stdout.decode("utf-8", errors="replace")


def split_null_paths(raw: bytes) -> list[str]:
    """Split NUL-delimited git path output."""
    return [p for p in raw.decode("utf-8", errors="surrogateescape").split("\0") if p]


def resolve_repo(repo_arg: str | None) -> Path:
    """Resolve the target git repository root."""
    if repo_arg:
        return Path(repo_arg).resolve()
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            stderr=subprocess.DEVNULL,
        )
        return Path(out.decode("utf-8").strip()).resolve()
    except subprocess.CalledProcessError:
        return Path(__file__).resolve().parent.parent


def check_staged(repo: Path) -> list[str]:
    """Inspect all staged files using index blob contents."""
    raw_paths = run_git(
        repo,
        ["diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
        binary=True,
    )
    assert isinstance(raw_paths, bytes)
    findings: list[str] = []
    for rel_path in split_null_paths(raw_paths):
        blob = run_git(repo, ["show", f":{rel_path}"], binary=True)
        assert isinstance(blob, bytes)
        findings.extend(scan_blob(rel_path, blob))
    return findings


def check_all(repo: Path) -> list[str]:
    """Scan all git-tracked files from disk (captures uncommitted updates)."""
    raw_paths = run_git(repo, ["ls-files", "-z"], binary=True)
    assert isinstance(raw_paths, bytes)
    findings: list[str] = []
    for rel_path in split_null_paths(raw_paths):
        file_path = repo / rel_path
        if file_path.is_file():
            raw = file_path.read_bytes()
            findings.extend(scan_blob(rel_path, raw))
        else:
            findings.extend(f"{rel_path}: [{r}] {d}" for r, d in check_blocked_path(rel_path))
    return findings


def check_commit_shas(repo: Path, shas: Iterable[str]) -> list[str]:
    """Scan commit messages and added/modified blobs for the given commit SHAs."""
    findings: list[str] = []
    seen: set[str] = set()
    for sha in shas:
        sha = sha.strip()
        if not sha or sha in seen:
            continue
        seen.add(sha)
        short = sha[:7]
        msg = run_git(repo, ["log", "-1", "--format=%B", sha], binary=False)
        assert isinstance(msg, str)
        findings.extend(check_commit_message(msg, mode="push", label=f"commit {short} message"))

        raw_paths = run_git(
            repo,
            [
                "diff-tree",
                "--no-commit-id",
                "--name-only",
                "-r",
                "--root",
                "-m",
                "--first-parent",
                "--diff-filter=ACMR",
                "-z",
                sha,
            ],
            binary=True,
        )
        assert isinstance(raw_paths, bytes)
        for rel_path in split_null_paths(raw_paths):
            blob = run_git(repo, ["show", f"{sha}:{rel_path}"], binary=True)
            assert isinstance(blob, bytes)
            findings.extend(scan_blob(rel_path, blob, label=f"{short}:{rel_path}"))
    return findings


def check_commits(repo: Path, revs: list[str]) -> list[str]:
    """Resolve revision arguments via git rev-list and check every resulting commit."""
    out = run_git(repo, ["rev-list", *revs], binary=False)
    assert isinstance(out, str)
    return check_commit_shas(repo, out.splitlines())


def check_pre_push(repo: Path, stdin_text: str) -> list[str]:
    """Read pre-push ref lines from stdin and inspect all outgoing commits."""
    shas: list[str] = []
    for raw_line in stdin_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 4:
            continue
        _local_ref, local_sha, _remote_ref, remote_sha = parts[:4]
        if local_sha == ZERO_SHA:
            continue
        if remote_sha == ZERO_SHA:
            out = run_git(repo, ["rev-list", local_sha, "--not", "--remotes"], binary=False)
        else:
            out = run_git(repo, ["rev-list", f"{remote_sha}..{local_sha}"], binary=False)
        assert isinstance(out, str)
        shas.extend(out.splitlines())
    return check_commit_shas(repo, shas)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check files, commit messages, and commits for sensitive data."
    )
    parser.add_argument("--repo", help="Git repository root path.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--staged", action="store_true", help="Scan staged files.")
    group.add_argument("--commit-msg", metavar="PATH", help="Scan commit message file.")
    group.add_argument("--commits", nargs="+", metavar="REV", help="Scan commits from rev-list.")
    group.add_argument("--pre-push", action="store_true", help="Scan outgoing pre-push commits.")
    group.add_argument("--all", action="store_true", help="Scan all tracked files on disk.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo = resolve_repo(args.repo)
    findings: list[str] = []

    if args.staged:
        findings = check_staged(repo)
    elif args.commit_msg:
        raw_msg = Path(args.commit_msg).read_text(encoding="utf-8", errors="replace")
        cleaned = clean_commit_msg_for_hook(raw_msg)
        findings = check_commit_message(cleaned, mode="commit-msg", label="commit-msg")
    elif args.commits:
        findings = check_commits(repo, args.commits)
    elif args.pre_push:
        findings = check_pre_push(repo, sys.stdin.read())
    elif args.all:
        findings = check_all(repo)

    if findings:
        print("Sensitive data or forbidden commit check failed:", file=sys.stderr)
        for item in findings:
            print(f"  - {item}", file=sys.stderr)
        print(
            "Remove secrets, personal paths, blocked files, or WIP/private markers before continuing.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
