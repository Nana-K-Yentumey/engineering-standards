#!/usr/bin/env python3
"""Lint commit messages against Conventional Commits 1.0.0 and the engineering-standards rules.

Usage:
    check_commit_msg.py MESSAGE_FILE                # as a git commit-msg hook
    check_commit_msg.py -m "feat(api): add search"  # one message given inline
    check_commit_msg.py --range origin/main..HEAD   # every commit in a range
    git log -1 --format=%B | check_commit_msg.py -  # a message on standard input

Exit status: 0 when no message has errors (warnings are allowed unless --strict),
1 when at least one message has errors, 2 for usage problems such as an invalid range.

Standard library only, Python 3.9+, so it can be copied into any repository unchanged.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TYPES = (
    "build",
    "chore",
    "ci",
    "docs",
    "feat",
    "fix",
    "perf",
    "refactor",
    "revert",
    "style",
    "test",
)
HEADER_SOFT_LIMIT = 72
HEADER_HARD_LIMIT = 100
BODY_SOFT_LIMIT = 72
BODY_HARD_LIMIT = 100
SCISSORS_LINE = "# ------------------------ >8 ------------------------"

HEADER_PATTERN = re.compile(r"^(?P<type>[A-Za-z]+)(?:\((?P<scope>[^()]*)\))?(?P<breaking>!)?: (?P<description>.*)$")
MISSING_SPACE_PATTERN = re.compile(r"^[A-Za-z]+(?:\([^()]*\))?!?:\S")
SPACE_BEFORE_COLON_PATTERN = re.compile(r"^[A-Za-z]+(?:\([^()]*\))?!?\s+:")
SCOPE_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._/,-]*$")
BREAKING_FOOTER_PATTERN = re.compile(r"^BREAKING[ -]CHANGE: \S")
MISCASED_BREAKING_PATTERN = re.compile(r"^(?i:breaking[ -]change)\s*:")
URL_PATTERN = re.compile(r"https?://\S+")
AI_ATTRIBUTION_PATTERNS = (
    re.compile(r"(?i)^co-authored-by:.*\b(claude|anthropic|copilot|chatgpt|openai|gemini|cursor|codex)\b"),
    re.compile(r"(?i)noreply@anthropic\.com"),
    re.compile(r"(?i)generated (with|by)\b.*\b(claude|chatgpt|copilot|gemini|cursor|codex)\b"),
)

THIRD_PERSON_OR_PAST = frozenset(
    {
        "adds",
        "added",
        "allows",
        "allowed",
        "bumps",
        "bumped",
        "changes",
        "changed",
        "cleans",
        "cleaned",
        "converts",
        "converted",
        "corrects",
        "corrected",
        "creates",
        "created",
        "deletes",
        "deleted",
        "disables",
        "disabled",
        "enables",
        "enabled",
        "fixes",
        "fixed",
        "handles",
        "handled",
        "implements",
        "implemented",
        "improves",
        "improved",
        "introduces",
        "introduced",
        "makes",
        "made",
        "merges",
        "merged",
        "moves",
        "moved",
        "refactors",
        "refactored",
        "removes",
        "removed",
        "renames",
        "renamed",
        "replaces",
        "replaced",
        "returns",
        "returned",
        "supports",
        "supported",
        "updates",
        "updated",
        "upgrades",
        "upgraded",
        "uses",
        "used",
        "wrote",
        "writes",
    }
)
IMPERATIVE_EXCEPTIONS = frozenset(
    {
        "bleed",
        "breed",
        "embed",
        "exceed",
        "feed",
        "need",
        "proceed",
        "seed",
        "shed",
        "shred",
        "speed",
        "succeed",
        "bring",
        "ping",
        "ring",
        "sing",
        "sling",
        "spring",
        "string",
        "swing",
        "thing",
        "wing",
    }
)
# A second change-verb after "and", a comma or a semicolon: "add csv import and fix date parsing".
SECOND_ACTION = re.compile(
    r"(?:\band\b|&|\bplus\b|[,;])\s+(?:also\s+)?(?:add|fix|remove|update|refactor|rename|move|bump|upgrade|"
    r"document|format|tidy|clean|improve|replace|drop|extract|implement|introduce|migrate|revert|correct)\b"
)
# "between create and update", "both add and remove": one change that names two operations.
PAIRED_PHRASE = re.compile(r"\b(?:between|both)\b")
VAGUE_DESCRIPTIONS = frozenset(
    {
        "bug",
        "bug fix",
        "bugfix",
        "bugs",
        "change",
        "changed",
        "changes",
        "cleanup",
        "clean up",
        "commit",
        "done",
        "final",
        "final changes",
        "fix",
        "fix bug",
        "fix bugs",
        "fix issue",
        "fix issues",
        "fixed",
        "fixed bug",
        "fixes",
        "improvements",
        "minor",
        "minor changes",
        "minor fixes",
        "misc",
        "more changes",
        "refactor",
        "refactoring",
        "save",
        "small changes",
        "small fixes",
        "stuff",
        "temp",
        "test",
        "testing",
        "tests",
        "tmp",
        "tweak",
        "tweaks",
        "update",
        "update code",
        "update files",
        "updated",
        "updates",
        "various fixes",
        "wip",
        "work in progress",
        "asdf",
    }
)


@dataclass(frozen=True)
class Finding:
    """One problem found in a commit message."""

    severity: str  # "error" or "warning"
    message: str

    @property
    def is_error(self) -> bool:
        return self.severity == "error"


def clean_message(raw: str, *, strip_comments: bool) -> str:
    """Return the message as git would store it: no scissors section, optionally no comments."""
    lines = raw.splitlines()
    if SCISSORS_LINE in lines:
        lines = lines[: lines.index(SCISSORS_LINE)]
    if strip_comments:
        lines = [line for line in lines if not line.startswith("#")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(line.rstrip("\r") for line in lines)


def lint_message(message: str, allowed_types: Sequence[str] = DEFAULT_TYPES) -> list[Finding]:
    """Check one cleaned commit message and return every problem found."""
    lines = message.splitlines()
    if not lines or not lines[0].strip():
        return [Finding("error", "The message is empty.")]

    header = lines[0]
    special = _check_special_headers(header)
    if special is not None:
        return special

    match = HEADER_PATTERN.match(header)
    if match is None:
        return [_diagnose_malformed_header(header)]

    findings: list[Finding] = []
    findings += _check_type(match.group("type"), allowed_types)
    findings += _check_scope(match.group("scope"))
    findings += _check_description(match.group("description"))
    findings += _check_header_length(header)
    findings += _check_body_and_footers(lines, has_bang=match.group("breaking") == "!")
    return findings


def _check_special_headers(header: str) -> list[Finding] | None:
    """Handle merge, revert and autosquash headers, which follow their own rules."""
    if header.startswith("Merge "):
        return []
    if re.match(r'^Revert ".*"$', header):
        return [
            Finding(
                "warning",
                'Git\'s default revert header. Prefer "revert: <original header>" and keep '
                '"This reverts commit <sha>." plus the reason in the body.',
            )
        ]
    if header.startswith(("fixup! ", "squash! ", "amend! ")):
        return [
            Finding(
                "warning",
                "Autosquash commit: fold it in with `git rebase --autosquash` before the branch is merged.",
            )
        ]
    return None


def _diagnose_malformed_header(header: str) -> Finding:
    if MISSING_SPACE_PATTERN.match(header):
        return Finding("error", "Add a single space after the colon: 'type(scope): description'.")
    if SPACE_BEFORE_COLON_PATTERN.match(header):
        return Finding("error", "Remove the space before the colon: 'type(scope): description'.")
    return Finding(
        "error",
        "The header must look like 'type(scope): description', for example 'fix(auth): reject expired refresh tokens'.",
    )


def _check_type(commit_type: str, allowed_types: Sequence[str]) -> list[Finding]:
    if commit_type != commit_type.lower():
        return [Finding("error", f"The type '{commit_type}' must be lowercase.")]
    if commit_type not in allowed_types:
        return [
            Finding(
                "error",
                f"Unknown type '{commit_type}'. Use one of: {', '.join(sorted(allowed_types))}.",
            )
        ]
    return []


def _check_scope(scope: str | None) -> list[Finding]:
    if scope is None:
        return []
    if not scope:
        return [Finding("error", "Empty scope '()': name the area changed or drop the parentheses.")]
    if not SCOPE_PATTERN.match(scope):
        return [
            Finding(
                "error",
                f"The scope '{scope}' must be lowercase letters, digits, '.', '_', '/', ',' or '-'.",
            )
        ]
    return []


def _check_description(description: str) -> list[Finding]:
    if not description.strip():
        return [Finding("error", "The description after the colon is missing.")]
    if description != description.strip():
        return [Finding("error", "Use exactly one space after the colon and no trailing spaces.")]
    findings = []
    if description.endswith("."):
        findings.append(Finding("error", "Remove the full stop at the end of the header."))
    first_word = re.split(r"[\s:(]", description, maxsplit=1)[0]
    return findings + _check_first_word(first_word) + _check_scope_of_change(description)


def _check_first_word(word: str) -> list[Finding]:
    findings = []
    if _is_sentence_case(word):
        findings.append(
            Finding("error", f"Start the description with a lowercase verb: '{word.lower()}', not '{word}'.")
        )
    if _looks_non_imperative(word.lower()):
        findings.append(
            Finding(
                "warning",
                f"Use the imperative mood ('add', 'fix', 'remove'), not '{word.lower()}'. The header should "
                "complete the sentence 'If applied, this commit will ...'.",
            )
        )
    return findings


def _check_scope_of_change(description: str) -> list[Finding]:
    """Warn about descriptions too vague to use, or that bundle two changes into one commit."""
    normalized = " ".join(description.lower().split())
    findings = []
    if normalized in VAGUE_DESCRIPTIONS or len(normalized.split()) < 2:
        findings.append(
            Finding(
                "warning",
                "The description is too vague to be useful later. Say what changed and where, for "
                "example 'reject enrollment when the session is full'.",
            )
        )
    second_action = SECOND_ACTION.search(normalized)
    if second_action and not PAIRED_PHRASE.search(normalized[: second_action.start()]):
        findings.append(
            Finding(
                "warning",
                f"The header joins two actions ('{second_action.group(0).strip()} ...'). If they are separate "
                "changes, make two commits; if they are one change, describe it as one.",
            )
        )
    return findings


def _is_sentence_case(word: str) -> bool:
    """True for 'Add' or 'A'; false for acronyms and mixed case such as 'README' or 'JUnit'."""
    if not word or not word[0].isupper():
        return False
    rest = word[1:]
    return rest == "" or rest.islower()


def _looks_non_imperative(word: str) -> bool:
    if word in IMPERATIVE_EXCEPTIONS:
        return False
    if word in THIRD_PERSON_OR_PAST:
        return True
    return (len(word) > 3 and word.endswith("ed")) or (len(word) > 4 and word.endswith("ing"))


def _check_header_length(header: str) -> list[Finding]:
    length = len(header)
    if length > HEADER_HARD_LIMIT:
        return [Finding("error", f"The header is {length} characters; the maximum is {HEADER_HARD_LIMIT}.")]
    if length > HEADER_SOFT_LIMIT:
        return [
            Finding(
                "warning",
                f"The header is {length} characters; keep it at {HEADER_SOFT_LIMIT} or fewer (about 50 is ideal).",
            )
        ]
    return []


def _check_body_and_footers(lines: list[str], *, has_bang: bool) -> list[Finding]:
    findings: list[Finding] = []
    if len(lines) > 1 and lines[1].strip():
        findings.append(Finding("error", "Leave one blank line between the header and the body."))
    findings += _check_line_lengths(lines)
    findings += _check_footers(lines[1:], has_bang=has_bang)
    return findings


def _check_line_lengths(lines: list[str]) -> list[Finding]:
    long_lines: list[int] = []
    too_long_lines: list[int] = []
    for number, line in enumerate(lines[1:], start=2):
        if URL_PATTERN.search(line) or line.startswith("    "):
            continue  # URLs and indented code can't be wrapped
        if len(line) > BODY_HARD_LIMIT:
            too_long_lines.append(number)
        elif len(line) > BODY_SOFT_LIMIT:
            long_lines.append(number)
    findings = []
    if too_long_lines:
        findings.append(
            Finding(
                "error",
                f"Body line(s) {_format_numbers(too_long_lines)} exceed {BODY_HARD_LIMIT} characters; "
                f"wrap at {BODY_SOFT_LIMIT}.",
            )
        )
    if long_lines:
        findings.append(
            Finding(
                "warning",
                f"Body line(s) {_format_numbers(long_lines)} exceed {BODY_SOFT_LIMIT} characters; wrap them.",
            )
        )
    return findings


def _check_footers(body_lines: list[str], *, has_bang: bool) -> list[Finding]:
    findings: list[Finding] = []
    has_breaking_footer = any(BREAKING_FOOTER_PATTERN.match(line) for line in body_lines)
    for line in body_lines:
        if MISCASED_BREAKING_PATTERN.match(line) and not BREAKING_FOOTER_PATTERN.match(line):
            findings.append(
                Finding(
                    "error",
                    "Write the breaking-change footer exactly as 'BREAKING CHANGE: <explanation>'.",
                )
            )
    if has_bang and not has_breaking_footer:
        findings.append(
            Finding(
                "warning",
                "Breaking change marked with '!': add a 'BREAKING CHANGE:' footer with the migration path.",
            )
        )
    if has_breaking_footer and not has_bang:
        findings.append(
            Finding(
                "warning",
                "Breaking-change footer present: also add '!' before the colon so the header shows it.",
            )
        )
    if any(pattern.search(line) for line in body_lines for pattern in AI_ATTRIBUTION_PATTERNS):
        findings.append(
            Finding(
                "warning",
                "AI attribution found (co-author or 'generated with' line). "
                "Add it only with the user's explicit approval.",
            )
        )
    return findings


def _format_numbers(numbers: Sequence[int]) -> str:
    shown = ", ".join(str(number) for number in numbers[:5])
    return shown + (" ..." if len(numbers) > 5 else "")


def commits_in_range(revision_range: str, cwd: Path | None = None) -> list[tuple[str, str]]:
    """Return (short sha, message) pairs for every commit in a git revision range, oldest first."""
    completed = subprocess.run(
        ["git", "log", "--reverse", "--format=%h%x1f%B%x1e", revision_range],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if completed.returncode != 0:
        raise ValueError(f"git log failed for range '{revision_range}': {completed.stderr.strip()}")
    commits = []
    for raw_record in completed.stdout.split("\x1e"):
        record = raw_record.strip("\n")
        if not record:
            continue
        sha, _, body = record.partition("\x1f")
        commits.append((sha, clean_message(body, strip_comments=False)))
    return commits


def report(label: str, findings: Iterable[Finding], *, quiet: bool) -> None:
    findings = list(findings)
    if not findings:
        if not quiet:
            print(f"[ok]    {label}")
        return
    status = "error" if any(f.is_error for f in findings) else "warn"
    print(f"[{status}]{' ' * (6 - len(status))}{label}")
    for finding in findings:
        print(f"    {finding.severity}: {finding.message}")


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("message_file", nargs="?", help="Commit message file, or '-' for standard input.")
    source.add_argument("-m", "--message", help="A commit message to check.")
    source.add_argument("--range", dest="revision_range", help="A git revision range, e.g. origin/main..HEAD.")
    parser.add_argument("--types", help="Comma-separated allowed types (default: the Conventional Commits set).")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures.")
    parser.add_argument("--quiet", action="store_true", help="Print only messages with problems.")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    allowed_types = tuple(t.strip() for t in args.types.split(",")) if args.types else DEFAULT_TYPES

    try:
        if args.revision_range:
            messages = commits_in_range(args.revision_range)
            if not messages:
                print(f"No commits in range {args.revision_range}.")
                return 0
        elif args.message is not None:
            messages = [("message", clean_message(args.message, strip_comments=False))]
        elif args.message_file == "-":
            messages = [("stdin", clean_message(sys.stdin.read(), strip_comments=True))]
        else:
            path = Path(args.message_file)
            messages = [(str(path), clean_message(path.read_text(encoding="utf-8"), strip_comments=True))]
    except (OSError, ValueError) as error:
        print(f"check_commit_msg: {error}", file=sys.stderr)
        return 2

    failed = False
    for label, message in messages:
        findings = lint_message(message, allowed_types)
        header = message.splitlines()[0] if message else ""
        report(f"{label}  {header}" if args.revision_range else header or label, findings, quiet=args.quiet)
        if any(f.is_error for f in findings) or (args.strict and findings):
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:  # the reader closed the pipe early, e.g. `| head`
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(1)
