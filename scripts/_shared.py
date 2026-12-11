"""Helpers shared by preflight.py and repo_audit.py. Internal module; standard library only."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}
MAX_SCANNED_BYTES = 1_000_000
BINARY_SNIFF_BYTES = 8192


@dataclass(frozen=True)
class Finding:
    """One result from a check: what is wrong, where, and how to fix it."""

    severity: str  # "error", "warning" or "info"
    check: str  # short identifier such as "secret" or "debug-output"
    message: str
    location: str = ""  # "path" or "path:line"; empty for repository-wide findings
    hint: str = ""


class GitError(RuntimeError):
    """A git command failed; the message includes the command and git's own error output."""


def run_git(args: Sequence[str], cwd: Path) -> str:
    """Run a git command and return its standard output, raising GitError on failure."""
    command = ["git", "-c", "core.quotePath=false", *args]
    completed = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if completed.returncode != 0:
        raise GitError(f"`{' '.join(command)}` failed: {completed.stderr.strip()}")
    return completed.stdout


def git_root(path: Path) -> Path | None:
    """Return the top-level directory of the git repository containing path, or None."""
    try:
        return Path(run_git(["rev-parse", "--show-toplevel"], path).strip())
    except (GitError, OSError):
        return None


def current_branch(repo: Path) -> str:
    try:
        return run_git(["branch", "--show-current"], repo).strip()
    except GitError:
        return ""


def is_probably_binary(data: bytes) -> bool:
    return b"\x00" in data[:BINARY_SNIFF_BYTES]


def read_text_file(path: Path, max_bytes: int = MAX_SCANNED_BYTES) -> str | None:
    """Read a text file for scanning; None if it is missing, binary or larger than max_bytes."""
    try:
        if path.stat().st_size > max_bytes:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if is_probably_binary(data):
        return None
    return data.decode("utf-8", errors="replace")


# --- Secrets -------------------------------------------------------------------------------

# (kind, severity, pattern). Provider-specific formats are near-certain ("error"); generic
# key=value assignments are heuristics ("warning"). A named group "value" marks the secret part.
SECRET_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("AWS access key id", "error", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", "error", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("GitHub fine-grained token", "error", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("Slack token", "error", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", "error", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("Stripe live key", "error", re.compile(r"\b(?:sk|rk)_live_[0-9a-zA-Z]{20,}\b")),
    ("Anthropic API key", "error", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}\b")),
    ("OpenAI API key", "error", re.compile(r"\bsk-(?!ant-)(?:proj-)?[A-Za-z0-9_\-]{32,}\b")),
    (
        "private key block",
        "error",
        re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----"),
    ),
    (
        "credentials in a connection URL",
        "error",
        re.compile(
            r"(?i)\b(?:jdbc:)?(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis|amqps?)://"
            r"[^\s:/@'\"]+:(?P<value>[^\s@/'\"]{3,})@"
        ),
    ),
    ("password in a JDBC URL", "error", re.compile(r"(?i)jdbc:[^\s'\"]*[?&;]password=(?P<value>[^&;\s'\"]{3,})")),
    (
        "hard-coded secret in code",
        "warning",
        re.compile(
            r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\b"
            r"[\"']?\s*[:=]\s*[\"'](?P<value>[^\"'\s]{6,})[\"']"
        ),
    ),
    (
        "hard-coded secret in configuration",
        "warning",
        re.compile(
            r"(?i)^\s*[\w.-]*(?:password|passwd|secret|api[_-]?key|token)[\w.-]*\s*[=:]\s*"
            r"(?P<value>[^\s'\"#$}{<>()\[\],;]{6,})\s*$"
        ),
    ),
)

PLACEHOLDER_VALUE = re.compile(
    r"(?i)(changeme|change-me|change_me|example|your[_-]|<[^>]*>|\$\{|\{\{|%\(|xxx|\*\*\*|dummy|"
    r"placeholder|sample|fake|redacted|replace|secret123|password123|test)"
)


def find_secrets(line: str) -> list[tuple[str, str, str]]:
    """Return (kind, severity, masked value) for each likely secret on the line, skipping placeholders."""
    results = []
    for kind, severity, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(line):
            value = match.groupdict().get("value") or match.group(0)
            if PLACEHOLDER_VALUE.search(value):
                continue
            results.append((kind, severity, mask(value)))
    return results


def mask(value: str) -> str:
    """Show only enough of a secret to recognise it."""
    return value[:4] + "****" if len(value) > 8 else "****"


# --- Paths that should not be in version control -------------------------------------------

WRAPPER_JARS = re.compile(r"(^|/)(\.mvn/wrapper/maven-wrapper\.jar|gradle/wrapper/gradle-wrapper\.jar)$")

FORBIDDEN_PATHS: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"(^|/)\.env$"), "error", "environment file with real configuration (commit .env.example instead)"),
    (
        re.compile(r"(^|/)\.env\.(?!example$|sample$|template$|dist$)[^/]+$"),
        "error",
        "environment file with real configuration (commit .env.example instead)",
    ),
    (re.compile(r"(^|/)id_(rsa|dsa|ecdsa|ed25519)$"), "error", "private SSH key"),
    (re.compile(r"\.(pem|key|p12|pfx)$"), "error", "private key or certificate bundle"),
    (re.compile(r"\.(jks|keystore)$"), "warning", "Java keystore; fine only if it holds test data and no secrets"),
    (re.compile(r"\.tfstate(\.backup)?$"), "error", "Terraform state, which contains secrets and resource details"),
    (
        re.compile(
            r"(^|/)(node_modules|__pycache__|\.venv|venv|\.idea|\.gradle|\.terraform|\.pytest_cache|"
            r"\.mypy_cache|\.ruff_cache|htmlcov)/"
        ),
        "warning",
        "local or generated folder",
    ),
    (re.compile(r"(^|/)target/"), "warning", "Maven build output"),
    (re.compile(r"\.(class|pyc|pyo)$"), "warning", "compiled file"),
    (re.compile(r"\.(jar|war|ear)$"), "warning", "build artefact (wrapper jars are the exception)"),
    (re.compile(r"(^|/)(\.DS_Store|Thumbs\.db)$"), "warning", "operating-system file"),
    (re.compile(r"\.iml$"), "warning", "IDE project file"),
    (re.compile(r"\.log$"), "warning", "log file"),
    (re.compile(r"\.(sqlite3?|db)$"), "info", "database file; usually should not be versioned"),
)


def forbidden_path_reason(path: str) -> tuple[str, str] | None:
    """Return (severity, reason) if this path should not be tracked, else None."""
    if WRAPPER_JARS.search(path):
        return None
    for pattern, severity, reason in FORBIDDEN_PATHS:
        if pattern.search(path):
            return severity, reason
    return None


# The skill stores these template files without their leading dot, because saved skills drop
# hidden files. A copy that keeps the undotted name is silently ignored by git, GitHub and editors.
UNDOTTED_TEMPLATE_PATH = re.compile(
    r"^(?:github/(?:workflows/[^/]+|ISSUE_TEMPLATE/[^/]+|CODEOWNERS|dependabot\.ya?ml|PULL_REQUEST_TEMPLATE\.md)"
    r"|editorconfig|gitattributes|gitignore|pre-commit-config\.ya?ml)$"
)


def undotted_template_finding(path: str) -> Finding | None:
    """Flag a template file that was copied into a repository without restoring its leading dot."""
    if not UNDOTTED_TEMPLATE_PATH.match(path):
        return None
    return Finding(
        "error",
        "template-dot-missing",
        "Template file copied without its leading dot; tools only read the dotted name.",
        path,
        f"Rename it to .{path}",
    )


# --- Code checks ----------------------------------------------------------------------------

JAVA_LIKE = frozenset({".java", ".kt", ".kts", ".scala", ".groovy"})
JS_LIKE = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"})
C_STYLE = JAVA_LIKE | JS_LIKE | frozenset({".cs", ".go", ".swift", ".c", ".cc", ".cpp", ".h", ".hpp", ".rs", ".php"})
PYTHON = frozenset({".py"})


@dataclass(frozen=True)
class Rule:
    """A pattern that marks a problem, limited to some file suffixes (every file when empty)."""

    check: str
    severity: str
    pattern: re.Pattern[str]
    message: str
    hint: str = ""
    suffixes: frozenset[str] = frozenset()
    unless: re.Pattern[str] | None = None  # a line that also matches this is fine
    skip_paths: re.Pattern[str] | None = None  # files whose path matches this are exempt

    def applies_to(self, suffix: str) -> bool:
        return not self.suffixes or suffix in self.suffixes

    def skips(self, path: str) -> bool:
        return bool(self.skip_paths and self.skip_paths.search(path))

    def matches_line(self, line: str) -> bool:
        return bool(self.pattern.search(line)) and not (self.unless and self.unless.search(line))


# A verified false positive is silenced on its own line, naming the check:
#   value = "test data"  # standards: ignore[secret] fixture for the detector
SUPPRESSION = re.compile(r"standards:\s*ignore\[(?P<checks>[\w,\s-]+)\]")


def suppressed_checks(line: str) -> frozenset[str]:
    """The checks a line's `standards: ignore[...]` comment silences."""
    match = SUPPRESSION.search(line)
    if match is None:
        return frozenset()
    return frozenset(check.strip() for check in match.group("checks").split(",") if check.strip())


ISSUE_REFERENCE = re.compile(r"(#\d+|\b[A-Z][A-Z0-9]+-\d+\b|https?://)")
CONFLICT_MARKER = re.compile(r"^(<{7}|>{7})( |$)")
TEMPLATE_LEFTOVER = re.compile(r"\{\{[A-Z0-9_]+\}\}|(<!--|#|//)\s*TEMPLATE:")
# Folders of templates (templates/, repo-template/) hold placeholders on purpose: Jinja, Mustache or
# starter files. Case-sensitive, so .github/ISSUE_TEMPLATE/ is still checked.
TEMPLATE_DIRECTORY = re.compile(r"(^|/)(templates?|[\w.-]+[-_]template)/")
LEAKED_VALUE_HINT = "Remove it, load it from the environment or a secret manager, and rotate it if it was real."
COMMENTED_CODE_HINT = "Delete it; git keeps the history. Ignore this if it is prose."

LINE_RULES: tuple[Rule, ...] = (
    Rule("conflict-marker", "error", CONFLICT_MARKER, "Unresolved merge conflict marker."),
    Rule(
        "template-leftover",
        "error",
        TEMPLATE_LEFTOVER,
        "Template placeholder or guidance comment left in the file.",
        "Fill in or delete every {{...}} placeholder and TEMPLATE comment.",
        skip_paths=TEMPLATE_DIRECTORY,
    ),
    Rule(
        "debug-output",
        "warning",
        re.compile(r"System\.(out|err)\.print"),
        "Console output in Java code: use an SLF4J logger.",
        suffixes=JAVA_LIKE,
    ),
    Rule(
        "debug-output",
        "error",
        re.compile(r"\.printStackTrace\(\s*\)"),
        "printStackTrace() bypasses logging: log with the logger or rethrow with context.",
        suffixes=JAVA_LIKE,
    ),
    Rule(
        "debug-output",
        "error",
        re.compile(r"\b(breakpoint\(\)|pdb\.set_trace\(\)|ipdb\.set_trace\(\))"),
        "Debugger call left in Python code.",
        suffixes=PYTHON,
    ),
    Rule(
        "debug-output",
        "info",
        re.compile(r"^\s*print\("),
        "print() in Python code: use logging unless this is a CLI's user-facing output.",
        suffixes=PYTHON,
    ),
    Rule(
        "debug-output",
        "warning",
        re.compile(r"\bconsole\.(log|debug|trace)\("),
        "console output in JavaScript/TypeScript: use the project's logger or remove it.",
        suffixes=JS_LIKE,
    ),
    Rule(
        "debug-output",
        "error",
        re.compile(r"^\s*debugger\s*;?\s*$"),
        "debugger statement left in code.",
        suffixes=JS_LIKE,
    ),
    Rule(
        "debug-output",
        "error",
        re.compile(r"\b(binding\.pry|byebug)\b"),
        "Debugger call left in Ruby code.",
        suffixes=frozenset({".rb"}),
    ),
    Rule(
        "todo-without-issue",
        "warning",
        re.compile(r"(?://|#|/\*|^\s*\*|--|<!--)\s*(?:TODO|FIXME|XXX|HACK)\b"),
        "TODO/FIXME without an issue reference.",
        "Link it to a tracked issue, e.g. TODO(#42): ..., or do it now.",
        unless=ISSUE_REFERENCE,
    ),
    Rule(
        "focused-test",
        "error",
        re.compile(r"\b(?:(?:it|describe|test|context)\.only\(|fit\(|fdescribe\()"),
        "Focused test (.only/fit) silently skips the rest of the suite.",
        suffixes=C_STYLE | PYTHON,
    ),
    Rule(
        "skipped-test",
        "warning",
        re.compile(
            r"(@(?:[\w.]+\.)?(?:Disabled|Ignore)\b|\b(?:it|describe|test)\.skip\(|\bx(?:it|describe|test)\(|"
            r"@pytest\.mark\.skip(?:if)?\b|\bpytest\.skip\(|@unittest\.skip\w*\b)"
        ),
        "Disabled or skipped test without an issue reference.",
        "Fix the test or the code; if it must be skipped, link the issue that brings it back.",
        suffixes=C_STYLE | PYTHON,
        unless=ISSUE_REFERENCE,
    ),
    Rule(
        "commented-out-code",
        "warning",
        re.compile(
            r"^\s*//\s*(?:(?:if|for|while|return|else|try|catch)\b.*[;{]\s*$|[\w.$<>\[\]]+\s*(?:\(.*\)|=[^=].*);\s*$)"
        ),
        "Looks like commented-out code.",
        COMMENTED_CODE_HINT,
        suffixes=C_STYLE,
    ),
    Rule(
        "commented-out-code",
        "warning",
        re.compile(
            r"^\s*#\s*(?:def \w+\(|class \w+[(:]|import \w|from [\w.]+ import |return\b|print\(|"
            r"(?:if|for|while|elif) .+:\s*$|\w+\s*=\s*[\w.]+\()"
        ),
        "Looks like commented-out code.",
        COMMENTED_CODE_HINT,
        suffixes=PYTHON,
    ),
)

CONTENT_RULES: tuple[Rule, ...] = (
    Rule(
        "empty-catch",
        "error",
        re.compile(r"catch\s*(?:\([^)]*\))?\s*\{\s*(?:(?://[^\n]*\n\s*)|(?:/\*.*?\*/\s*))*\}", re.DOTALL),
        "Empty catch block swallows the exception.",
        "Handle it (recover, retry, translate with context) or let it propagate.",
        suffixes=C_STYLE,
    ),
    Rule(
        "catch-returns-default",
        "warning",
        re.compile(
            r"catch\s*\([^)]*\)\s*\{\s*(?://[^\n]*\n\s*)*return\s+(?:null|false|true|-?\d+|\"\"|Optional\.empty\(\)|"
            r"Collections\.empty\w*\(\)|List\.of\(\)|Map\.of\(\)|Set\.of\(\)|new\s+[\w.]+(?:<[^>]*>)?\(\))\s*;\s*\}"
        ),
        "Catch block returns a default value as if nothing happened.",
        "Let the exception propagate or translate it with context; a silent default hides failures.",
        suffixes=C_STYLE,
    ),
    Rule(
        "broad-catch",
        "info",
        re.compile(r"catch\s*\(\s*(?:final\s+)?(?:Exception|Throwable|Error)\s+\w+\s*\)"),
        "Broad catch of Exception/Throwable.",
        "Acceptable only in a boundary handler; elsewhere catch the specific exception.",
        suffixes=JAVA_LIKE,
    ),
    Rule(
        "empty-catch",
        "error",
        re.compile(r"\.catch\(\s*(?:\(\s*\w*\s*\)|\w+)\s*=>\s*(?:\{\s*\}|null|undefined)\s*\)"),
        "Promise rejection swallowed by an empty .catch().",
        "Handle the rejection or let it propagate to a handler that records it.",
        suffixes=JS_LIKE,
    ),
    Rule(
        "bare-except",
        "error",
        re.compile(r"^[ \t]*except\s*:", re.MULTILINE),
        "Bare 'except:' also catches KeyboardInterrupt and SystemExit.",
        "Catch the specific exception type.",
        suffixes=PYTHON,
    ),
    Rule(
        "empty-catch",
        "error",
        re.compile(
            r"^[ \t]*except\b[^\n:]*:[ \t]*(?:#[^\n]*)?\n(?:[ \t]*#[^\n]*\n)*[ \t]*(?:pass|\.\.\.)\b", re.MULTILINE
        ),
        "Exception silenced with pass.",
        "Handle it or let it propagate.",
        suffixes=PYTHON,
    ),
    Rule(
        "broad-catch",
        "info",
        re.compile(r"^[ \t]*except\s+\(?\s*(?:Exception|BaseException)\b", re.MULTILINE),
        "Broad 'except Exception'.",
        "Acceptable only at a boundary; elsewhere catch the specific exception.",
        suffixes=PYTHON,
    ),
)


def line_findings(path: str, line_number: int, line: str) -> list[Finding]:
    """Run the secret scan and every line rule that applies to this file type."""
    location = f"{path}:{line_number}"
    suffix = Path(path).suffix.lower()
    findings = [
        Finding(severity, "secret", f"Possible {kind} ({masked}).", location, LEAKED_VALUE_HINT)
        for kind, severity, masked in find_secrets(line)
    ]
    for rule in LINE_RULES:
        if rule.applies_to(suffix) and not rule.skips(path) and rule.matches_line(line):
            findings.append(Finding(rule.severity, rule.check, rule.message, location, rule.hint))
    silenced = suppressed_checks(line)
    return [finding for finding in findings if finding.check not in silenced]


def content_findings(path: str, content: str, relevant_lines: set[int] | None = None) -> list[Finding]:
    """Run the multi-line rules over a whole file; with relevant_lines, keep only matches touching them."""
    suffix = Path(path).suffix.lower()
    findings = []
    for rule in CONTENT_RULES:
        if not rule.applies_to(suffix):
            continue
        for match in rule.pattern.finditer(content):
            first = content.count("\n", 0, match.start()) + 1
            last = content.count("\n", 0, match.end()) + 1
            if rule.check in suppressed_checks(line_at(content, match.start())):
                continue
            if relevant_lines is None or relevant_lines.intersection(range(first, last + 1)):
                findings.append(Finding(rule.severity, rule.check, rule.message, f"{path}:{first}", rule.hint))
    return findings


def line_at(content: str, offset: int) -> str:
    """The full line of `content` that contains the character at `offset`."""
    start = content.rfind("\n", 0, offset) + 1
    end = content.find("\n", offset)
    return content[start : end if end != -1 else len(content)]


# --- Output ------------------------------------------------------------------------------------


def sort_findings(findings: Iterable[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.check, f.location))


def print_json_report(title: str, findings: Sequence[Finding]) -> None:
    ordered = sort_findings(findings)
    print(json.dumps({"title": title, "findings": [asdict(f) for f in ordered]}, indent=2))


def print_text_report(title: str, findings: Sequence[Finding], context_lines: Sequence[str] = ()) -> None:
    """Print findings grouped by severity, most serious first, with a summary line."""
    ordered = sort_findings(findings)
    print(title)
    for line in context_lines:
        print(line)
    for severity, heading in (("error", "ERRORS"), ("warning", "WARNINGS"), ("info", "INFO")):
        group = [f for f in ordered if f.severity == severity]
        if not group:
            continue
        print(f"\n{heading} ({len(group)})")
        for finding in group:
            where = f" {finding.location}" if finding.location else ""
            print(f"  [{finding.check}]{where}  {finding.message}")
            if finding.hint:
                print(f"      fix: {finding.hint}")
    counts = {s: sum(1 for f in ordered if f.severity == s) for s in SEVERITY_ORDER}
    print(f"\nSummary: {counts['error']} error(s), {counts['warning']} warning(s), {counts['info']} info.")
    if counts["error"]:
        print("Fix the errors first; they block the Definition of Done.")


def exit_code(findings: Sequence[Finding], *, strict: bool) -> int:
    """1 when there are errors (or, with strict, warnings); otherwise 0."""
    if any(f.severity == "error" for f in findings):
        return 1
    if strict and any(f.severity == "warning" for f in findings):
        return 1
    return 0


def run_cli(main: Callable[[], int]) -> None:
    """Run a CLI entry point, exiting quietly if the reader closes the pipe (e.g. `| head`)."""
    try:
        sys.exit(main())
    except BrokenPipeError:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())  # stop Python complaining while it flushes stdout
        sys.exit(1)


def import_commit_linter():
    """Import check_commit_msg from this directory, however the calling script was launched."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import check_commit_msg  # noqa: PLC0415 - imported lazily on purpose

    return check_commit_msg
