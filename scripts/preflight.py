#!/usr/bin/env python3
"""Check a change before committing or opening a PR.

Looks at the lines being added (not the whole repository) for secrets, debug output, swallowed
exceptions, skipped or focused tests, commented-out code, TODOs without issues, template
leftovers and conflict markers; at the files being added for things that should not be
versioned; and at the change as a whole for size, missing tests and commit-message quality.

Usage:
    preflight.py                     # staged changes: run this right before `git commit`
    preflight.py --worktree          # every uncommitted change, staged or not
    preflight.py --base origin/main  # the whole branch, including its commit messages

Exit status: 0 when there are no errors (warnings allowed unless --strict), 1 when errors were
found, 2 for usage problems such as running outside a git repository.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _docs import MARKDOWN_FILE, broken_links  # noqa: E402
from _shared import (  # noqa: E402 - path set up above so the script runs from anywhere
    C_STYLE,
    TEMPLATE_DIRECTORY,
    Finding,
    GitError,
    content_findings,
    current_branch,
    exit_code,
    forbidden_path_reason,
    git_root,
    import_commit_linter,
    is_probably_binary,
    line_findings,
    print_json_report,
    print_text_report,
    run_cli,
    run_git,
    undotted_template_finding,
)

LARGE_FILE_WARNING_BYTES = 1_000_000
LARGE_FILE_ERROR_BYTES = 10_000_000
DEFAULT_MAX_CHANGED_LINES = 400
MAX_CONTENT_SCAN_BYTES = 1_000_000

HUNK_HEADER = re.compile(r"^@@ -\d+(?:,(?P<old>\d+))? \+(?P<start>\d+)(?:,(?P<new>\d+))? @@")
TEST_PATH = re.compile(
    r"(^|/)(test|tests|__tests__|spec|specs)/|(^|/)test_[^/]*\.py$|_test\.(py|go)$|"
    r"\.(test|spec)\.[cm]?[jt]sx?$|(Test|Tests|IT)\.(java|kt)$|Tests?\.cs$"
)
SIZE_EXEMPT_PATH = re.compile(
    r"(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|uv\.lock|poetry\.lock|Pipfile\.lock|"
    r"Cargo\.lock|go\.sum|gradle\.lockfile|composer\.lock|Gemfile\.lock)$|"
    r"(^|/)__snapshots__/|\.snap$|\.min\.(js|css)$|\.svg$"
)
BRANCH_NAME = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert|spike|release|hotfix)/[a-z0-9][a-z0-9._-]*$"
)
ASSERTION = re.compile(r"\b(assert\w*|expect\(|verify\(|should)\b")
SOURCE_SUFFIXES = C_STYLE | {".py", ".rb"}


@dataclass
class ChangedFile:
    """A file touched by the change, with the lines it adds and removes."""

    path: str
    status: str  # first letter of git's status: A, M, D, R, C or T
    added_lines: dict[int, str] = field(default_factory=dict)
    removed_lines: list[str] = field(default_factory=list)

    @property
    def is_deleted(self) -> bool:
        return self.status == "D"

    @property
    def is_test(self) -> bool:
        return bool(TEST_PATH.search(self.path))

    @property
    def is_source(self) -> bool:
        return Path(self.path).suffix.lower() in SOURCE_SUFFIXES and not self.is_test


@dataclass(frozen=True)
class Mode:
    """Which change to inspect, and how to read the new version of a file."""

    name: str
    diff_args: tuple[str, ...]
    blob_prefix: str | None  # ":" for the index, "HEAD:" for the branch tip, None for the work tree

    def describe(self) -> str:
        return {"staged": "staged changes", "worktree": "uncommitted changes"}.get(
            self.name, f"branch changes since {self.name}"
        )


def select_mode(args: argparse.Namespace) -> Mode:
    if args.base:
        return Mode(args.base, ("diff", f"{args.base}...HEAD"), "HEAD:")
    if args.worktree:
        return Mode("worktree", ("diff", "HEAD"), None)
    return Mode("staged", ("diff", "--cached"), ":")


def collect_changes(repo: Path, mode: Mode) -> dict[str, ChangedFile]:
    """Parse git's name-status and zero-context patch output into ChangedFile records."""
    files: dict[str, ChangedFile] = {}
    tokens = run_git([*mode.diff_args, "--name-status", "-z", "-M", "--no-ext-diff"], repo).split("\0")
    index = 0
    while index < len(tokens) and tokens[index]:
        status = tokens[index][0]
        if status in "RC":  # renames and copies list the old path, then the new one
            path = tokens[index + 2]
            index += 3
        else:
            path = tokens[index + 1]
            index += 2
        files[path] = ChangedFile(path, status)

    patch = run_git([*mode.diff_args, "--unified=0", "--no-color", "--no-ext-diff", "-M"], repo)
    PatchReader(patch, files).read()
    return files


class PatchReader:
    """Walks a zero-context unified diff and records each file's added and removed lines."""

    def __init__(self, patch: str, files: dict[str, ChangedFile]) -> None:
        self._lines = patch.splitlines()
        self._files = files
        self._position = 0
        self._added_to: ChangedFile | None = None
        self._removed_from: ChangedFile | None = None

    def read(self) -> None:
        while self._position < len(self._lines):
            line = self._lines[self._position]
            self._position += 1
            if line.startswith("diff --git "):
                self._added_to, self._removed_from = None, None
            elif line.startswith("--- "):
                self._removed_from = self._files.get(_diff_path(line[4:], "a/"))
            elif line.startswith("+++ "):
                self._added_to = self._files.get(_diff_path(line[4:], "b/"))
                self._removed_from = self._removed_from or self._added_to
            elif line.startswith("@@"):
                self._read_hunk(line)

    def _read_hunk(self, header_line: str) -> None:
        """Consume exactly the lines the hunk header announces.

        Counting matters: file content that starts with "+++" or "---" must never be mistaken
        for the next file's header.
        """
        header = HUNK_HEADER.match(header_line)
        if header is None:
            return
        old_remaining = int(header.group("old") or 1)
        new_remaining = int(header.group("new") or 1)
        new_number = int(header.group("start"))
        while (old_remaining > 0 or new_remaining > 0) and self._position < len(self._lines):
            body = self._lines[self._position]
            if body.startswith("+") and new_remaining > 0:
                if self._added_to is not None:
                    self._added_to.added_lines[new_number] = body[1:]
                new_number += 1
                new_remaining -= 1
            elif body.startswith("-") and old_remaining > 0:
                if self._removed_from is not None:
                    self._removed_from.removed_lines.append(body[1:])
                old_remaining -= 1
            elif not body.startswith("\\"):
                return  # not part of this hunk; leave it for read()
            self._position += 1


def _diff_path(raw: str, prefix: str) -> str:
    raw = raw.rstrip("\t")
    if raw.startswith('"') and raw.endswith('"'):
        raw = raw[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return raw[len(prefix) :] if raw.startswith(prefix) else raw


def read_new_version(repo: Path, mode: Mode, path: str) -> bytes | None:
    """Return the new content of a changed file, or None if it can't be read."""
    if mode.blob_prefix is None:
        try:
            return (repo / path).read_bytes()
        except OSError:
            return None
    completed = subprocess.run(
        ["git", "cat-file", "blob", f"{mode.blob_prefix}{path}"],
        cwd=repo,
        capture_output=True,
        check=False,
    )
    return completed.stdout if completed.returncode == 0 else None


def blob_size(repo: Path, mode: Mode, path: str) -> int | None:
    if mode.blob_prefix is None:
        try:
            return (repo / path).stat().st_size
        except OSError:
            return None
    try:
        return int(run_git(["cat-file", "-s", f"{mode.blob_prefix}{path}"], repo).strip())
    except (GitError, ValueError):
        return None


def check_files(repo: Path, mode: Mode, files: dict[str, ChangedFile]) -> list[Finding]:
    findings: list[Finding] = []
    for changed in files.values():
        if changed.is_deleted:
            if changed.is_test:
                findings.append(
                    Finding(
                        "warning",
                        "test-deleted",
                        "Test file deleted.",
                        changed.path,
                        "Make sure the behaviour is still covered and explain the removal in the PR.",
                    )
                )
            continue
        findings += _check_path_and_size(repo, mode, changed)
        for number, text in changed.added_lines.items():
            findings += line_findings(changed.path, number, text)
        findings += _check_content(repo, mode, changed)
        findings += _check_doc_links(repo, mode, changed)
        findings += _check_removed_assertions(changed)
    return findings


def _check_path_and_size(repo: Path, mode: Mode, changed: ChangedFile) -> list[Finding]:
    findings = []
    if changed.status in "AR":
        reason = forbidden_path_reason(changed.path)
        if reason is not None:
            severity, why = reason
            findings.append(
                Finding(
                    severity,
                    "forbidden-file",
                    f"Should not be committed: {why}.",
                    changed.path,
                    "Unstage it (git restore --staged <path>) and add a .gitignore rule.",
                )
            )
        misnamed = undotted_template_finding(changed.path)
        if misnamed is not None:
            findings.append(misnamed)
    size = blob_size(repo, mode, changed.path)
    if size is not None and size >= LARGE_FILE_WARNING_BYTES:
        severity = "error" if size >= LARGE_FILE_ERROR_BYTES else "warning"
        findings.append(
            Finding(
                severity,
                "large-file",
                f"Large file ({size / 1_000_000:.1f} MB).",
                changed.path,
                "Keep large binaries out of git; use Git LFS or an artefact store if it must be versioned.",
            )
        )
    return findings


def _check_content(repo: Path, mode: Mode, changed: ChangedFile) -> list[Finding]:
    if not changed.added_lines or Path(changed.path).suffix.lower() not in SOURCE_SUFFIXES:
        return []
    data = read_new_version(repo, mode, changed.path)
    if data is None or len(data) > MAX_CONTENT_SCAN_BYTES or is_probably_binary(data):
        return []
    text = data.decode("utf-8", errors="replace")
    return content_findings(changed.path, text, relevant_lines=set(changed.added_lines))


def _check_doc_links(repo: Path, mode: Mode, changed: ChangedFile) -> list[Finding]:
    """Relative links added to a Markdown file must point at files that exist in the work tree."""
    if not changed.added_lines or not MARKDOWN_FILE.search(changed.path) or TEMPLATE_DIRECTORY.search(changed.path):
        return []
    data = read_new_version(repo, mode, changed.path)
    if data is None or is_probably_binary(data):
        return []
    text = data.decode("utf-8", errors="replace")
    return [
        Finding(
            "warning",
            "doc-broken-link",
            f"Link to a file that doesn't exist: {target}",
            f"{changed.path}:{line}",
            "Fix the path or remove the link.",
        )
        for line, target in broken_links(changed.path, text, lambda path: (repo / path).exists())
        if line in changed.added_lines
    ]


def _check_removed_assertions(changed: ChangedFile) -> list[Finding]:
    if not changed.is_test:
        return []
    removed = sum(1 for line in changed.removed_lines if ASSERTION.search(line))
    added = sum(1 for line in changed.added_lines.values() if ASSERTION.search(line))
    if removed > added:
        return [
            Finding(
                "warning",
                "assertions-removed",
                f"{removed - added} more assertion line(s) removed than added in this test file.",
                changed.path,
                "Confirm the behaviour is still verified; never weaken tests to get green.",
            )
        ]
    return []


def check_change(files: dict[str, ChangedFile], max_lines: int) -> list[Finding]:
    findings: list[Finding] = []
    sources_changed = any(f.is_source and f.added_lines for f in files.values())
    tests_changed = any(f.is_test for f in files.values())
    if sources_changed and not tests_changed:
        findings.append(
            Finding(
                "info",
                "no-tests-changed",
                "Source code changed but no test files did.",
                hint="Behaviour changes need tests; bug fixes need a regression test.",
            )
        )
    counted = [f for f in files.values() if not SIZE_EXEMPT_PATH.search(f.path)]
    changed_lines = sum(len(f.added_lines) + len(f.removed_lines) for f in counted)
    if changed_lines > max_lines:
        findings.append(
            Finding(
                "warning",
                "large-change",
                f"{changed_lines} changed lines (excluding lockfiles and snapshots).",
                hint=f"Reviews degrade past about {max_lines} lines; split into smaller PRs if you can.",
            )
        )
    return findings


def check_branch(repo: Path) -> list[Finding]:
    branch = current_branch(repo)
    if not branch:
        return [
            Finding(
                "info",
                "detached-head",
                "Detached HEAD: commits made here are easy to lose.",
                hint="Create a branch: git switch -c <type>/<summary>",
            )
        ]
    if branch in {"main", "master"}:
        return [
            Finding(
                "warning",
                "on-main",
                f"You are on '{branch}'.",
                hint="Work on a short-lived branch: git switch -c <type>/<issue>-<summary>",
            )
        ]
    if not BRANCH_NAME.match(branch):
        return [
            Finding(
                "warning",
                "branch-name",
                f"Branch '{branch}' doesn't follow <type>/<issue>-<summary>.",
                hint="For example feat/42-student-enrollment-api (rename with git branch -m).",
            )
        ]
    return []


def check_commit_messages(repo: Path, base: str) -> list[Finding]:
    linter = import_commit_linter()
    findings = []
    for sha, message in linter.commits_in_range(f"{base}..HEAD", cwd=repo):
        header = message.splitlines()[0] if message else ""
        for problem in linter.lint_message(message):
            findings.append(Finding(problem.severity, "commit-message", problem.message, f"{sha} {header[:60]}"))
    return findings


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--worktree", action="store_true", help="Check all uncommitted changes against HEAD.")
    target.add_argument(
        "--base", help="Check the branch against this base (e.g. origin/main), including commit messages."
    )
    parser.add_argument("--repo", default=".", help="Path inside the repository (default: current directory).")
    parser.add_argument(
        "--max-lines",
        type=int,
        default=DEFAULT_MAX_CHANGED_LINES,
        help=f"Warn when a change exceeds this many lines (default {DEFAULT_MAX_CHANGED_LINES}).",
    )
    parser.add_argument("--json", action="store_true", help="Print findings as JSON.")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures.")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    repo = git_root(Path(args.repo).resolve())
    if repo is None:
        print(f"preflight: {args.repo} is not inside a git repository.", file=sys.stderr)
        return 2
    mode = select_mode(args)
    try:
        files = collect_changes(repo, mode)
        if not files:
            print(f"Nothing to check: no {mode.describe()}. Stage files first, or use --worktree or --base.")
            return 0
        findings = check_files(repo, mode, files)
        findings += check_change(files, args.max_lines)
        findings += check_branch(repo)
        if args.base:
            findings += check_commit_messages(repo, args.base)
    except (GitError, ValueError) as error:
        print(f"preflight: {error}", file=sys.stderr)
        return 2

    title = f"Preflight: {mode.describe()} in {repo} ({len(files)} file(s))"
    if args.json:
        print_json_report(title, findings)
    else:
        print_text_report(title, findings)
    return exit_code(findings, strict=args.strict)


if __name__ == "__main__":
    run_cli(main)
