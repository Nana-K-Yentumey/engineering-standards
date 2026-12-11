#!/usr/bin/env python3
"""Audit a whole repository against the engineering-standards skill.

Checks documentation, licence, ignore rules, tracked junk and secrets, code-level red flags,
CI hardening, dependency automation, ecosystem tooling (Java, Python, Node, Docker, Terraform,
SQL migrations) and commit history. With --github and an authenticated `gh` CLI it also checks
the repository description, topics, branch protection and Dependabot alerts.

Usage:
    repo_audit.py [PATH] [--github] [--commits N] [--json] [--strict]

Exit status: 0 when there are no errors (warnings allowed unless --strict), 1 when errors were
found, 2 for usage problems such as a missing path.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _docs import MARKDOWN_FILE, broken_links, missing_command_files  # noqa: E402
from _shared import (  # noqa: E402 - path set up above so the script runs from anywhere
    CONFLICT_MARKER,
    JAVA_LIKE,
    JS_LIKE,
    PYTHON,
    TEMPLATE_DIRECTORY,
    TEMPLATE_LEFTOVER,
    Finding,
    GitError,
    Rule,
    content_findings,
    current_branch,
    exit_code,
    find_secrets,
    forbidden_path_reason,
    git_root,
    import_commit_linter,
    line_at,
    line_findings,
    print_json_report,
    print_text_report,
    read_text_file,
    run_cli,
    run_git,
    suppressed_checks,
    undotted_template_finding,
)

SKIPPED_DIRECTORIES = {
    ".git",
    "node_modules",
    "target",
    "build",
    "dist",
    ".venv",
    "venv",
    "__pycache__",
    ".gradle",
    ".idea",
    ".terraform",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "coverage",
    "htmlcov",
    ".next",
}
NOT_SCANNED_FOR_CODE = re.compile(
    r"(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|uv\.lock|poetry\.lock|Pipfile\.lock|Cargo\.lock|"
    r"go\.sum|gradle\.lockfile)$|\.min\.(js|css)$|(^|/)(vendor|third_party)/"
)
MAX_FILES = 20_000
MAX_EXAMPLES = 5
MAX_SECRET_FINDINGS = 50
CHECKED_FOR_EVERY_FILE = frozenset({"secret", "conflict-marker", "template-leftover"})
GroupedLocations = dict[tuple[str, str, str], list[str]]  # (severity, check, message) -> "path:line" list
LARGE_TRACKED_FILE_BYTES = 5_000_000
STALE_AFTER_DAYS = 180
COMMIT_CONFORMANCE_TARGET = 0.8

SOURCE_SUFFIXES = JAVA_LIKE | JS_LIKE | PYTHON | frozenset({".go", ".rb", ".cs", ".php", ".rs", ".swift"})
SQL_KEYWORDS = r"\b(?:select|insert|update|delete|where|values)\b"
SQL_CONCATENATION = re.compile(
    rf"(?i)\"[^\"\n]*{SQL_KEYWORDS}[^\"\n]*\"\s*\+\s*[A-Za-z_]|'[^'\n]*{SQL_KEYWORDS}[^'\n]*'\s*\+\s*[A-Za-z_]"
)
SQL_INTERPOLATION_JS = re.compile(r"(?i)`[^`]*\b(?:select|insert|update|delete)\b[^`]*\$\{")
SQL_FORMATTING_PYTHON = re.compile(
    rf"(?i)\.execute\(\s*f[\"']|[\"'][^\"'\n]*{SQL_KEYWORDS}[^\"'\n]*[\"']\s*(?:%\s*[\w(]|\.format\()"
)
REPO_RULES: tuple[Rule, ...] = (
    Rule(
        "sql-concatenation",
        "warning",
        SQL_CONCATENATION,
        "SQL built by string concatenation (injection risk): bind parameters instead.",
        suffixes=JAVA_LIKE | JS_LIKE | PYTHON | frozenset({".cs", ".php"}),
    ),
    Rule(
        "sql-concatenation",
        "warning",
        SQL_INTERPOLATION_JS,
        "SQL built with a template literal (injection risk): use the driver's parameters.",
        suffixes=JS_LIKE,
    ),
    Rule(
        "sql-concatenation",
        "warning",
        SQL_FORMATTING_PYTHON,
        "SQL built with f-strings, % or .format() (injection risk): pass parameters to execute().",
        suffixes=PYTHON,
    ),
    Rule(
        "shell-true",
        "warning",
        re.compile(r"\bshell\s*=\s*True\b"),
        "subprocess running through a shell: pass an argument list instead.",
        suffixes=PYTHON,
    ),
    Rule(
        "tls-verification-off",
        "warning",
        re.compile(r"\bverify\s*=\s*False\b"),
        "TLS certificate verification disabled.",
        suffixes=PYTHON,
    ),
    Rule(
        "unsafe-yaml",
        "warning",
        re.compile(r"\byaml\.load\((?![^)]*Loader\s*=\s*(?:yaml\.)?C?SafeLoader)"),
        "yaml.load without SafeLoader: use yaml.safe_load.",
        suffixes=PYTHON,
    ),
    Rule(
        "eval",
        "warning",
        re.compile(r"(?<![\w.])eval\("),
        "eval on dynamic input is a code-injection risk.",
        suffixes=PYTHON | JS_LIKE,
    ),
    Rule(
        "xss-sink",
        "warning",
        re.compile(r"\.innerHTML\s*=|\bnew Function\("),
        "Unsafe HTML or code sink: use textContent, framework escaping or a sanitiser.",
        suffixes=JS_LIKE,
    ),
    Rule(
        "legacy-date",
        "info",
        re.compile(r"\bnew\s+java\.util\.Date\(|^import\s+java\.util\.Date;", re.MULTILINE),
        "java.util.Date in use: prefer java.time.",
        suffixes=JAVA_LIKE,
    ),
    Rule(
        "field-injection",
        "info",
        re.compile(r"@Autowired\s+(?:private|protected|public)\s+(?:final\s+)?[\w.<>,\[\]? ]+\s+\w+\s*;"),
        "Field injection with @Autowired: prefer constructor injection.",
        suffixes=JAVA_LIKE,
    ),
    Rule(
        "tls-verification-off",
        "warning",
        re.compile(r"(?s)boolean\s+verify\s*\([^)]*\)\s*\{\s*return\s+true;"),
        "HostnameVerifier that accepts every host.",
        suffixes=JAVA_LIKE,
    ),
)
GITHUB_URL = re.compile(r"github\.com[:/](?P<owner>[\w.-]+)/(?P<name>[\w.-]+?)(?:\.git)?/?$")

UNTRUSTED_CONTEXT = re.compile(
    r"\$\{\{\s*github\.(?:event\.(?:issue|pull_request|comment|review|review_comment|discussion|"
    r"head_commit|commits|pages|workflow_run)\b[^}]*|head_ref)\s*\}\}"
)
USES_LINE = re.compile(r"^\s*(?:-\s*)?uses:\s*[\"']?([^\"'\s#]+)")
FROM_LINE = re.compile(r"^\s*FROM\s+(?:--\S+\s+)*(?P<image>\S+)(?:\s+AS\s+(?P<alias>\S+))?", re.IGNORECASE)
DOCKERFILE_LINE_RULES: tuple[Rule, ...] = (
    Rule(
        "docker-remote-add",
        "warning",
        re.compile(r"^\s*ADD\s+https?://", re.IGNORECASE),
        "ADD from a URL: download with checksum verification instead.",
    ),
    Rule(
        "docker-pipe-to-shell",
        "warning",
        re.compile(r"(?:curl|wget)[^|\n]*\|\s*(?:ba)?sh\b"),
        "Piping a download into a shell.",
    ),
    Rule(
        "docker-recommends",
        "info",
        re.compile(r"apt-get\s+install(?!.*--no-install-recommends)"),
        "apt-get install without --no-install-recommends.",
    ),
)
OPTIONAL_PROJECT_FILES: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("security-policy-missing", ("SECURITY.md", ".github/SECURITY.md", "docs/SECURITY.md"), "No SECURITY.md."),
    (
        "contributing-missing",
        ("CONTRIBUTING.md", ".github/CONTRIBUTING.md", "docs/CONTRIBUTING.md"),
        "No CONTRIBUTING.md.",
    ),
    (
        "pr-template-missing",
        (
            ".github/PULL_REQUEST_TEMPLATE.md",
            ".github/pull_request_template.md",
            "PULL_REQUEST_TEMPLATE.md",
            "docs/pull_request_template.md",
        ),
        "No pull request template.",
    ),
    ("editorconfig-missing", (".editorconfig",), "No .editorconfig."),
    ("gitattributes-missing", (".gitattributes",), "No .gitattributes (line endings may differ between machines)."),
)


@dataclass
class RepoContext:
    """Everything the checks need to know about the repository, gathered once."""

    root: Path
    files: list[str]
    is_git: bool
    tags: list[str] = field(default_factory=list)
    _lowercase_index: dict[str, str] = field(default_factory=dict)
    _text_cache: dict[str, str | None] = field(default_factory=dict)
    _existing_paths: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self._lowercase_index = {path.lower(): path for path in self.files}
        self._existing_paths = set(self.files)
        for path in self.files:
            parent = posixpath.dirname(path)
            while parent and parent not in self._existing_paths:
                self._existing_paths.add(parent)
                parent = posixpath.dirname(parent)

    def exists(self, path: str) -> bool:
        """True for a file in the repository, or a folder holding one ('' and '.' are the root)."""
        return path in ("", ".") or path in self._existing_paths

    def find(self, *candidates: str) -> str | None:
        """Return the first candidate path present in the repository (case-insensitive)."""
        for candidate in candidates:
            match = self._lowercase_index.get(candidate.lower())
            if match is not None:
                return match
        return None

    def matching(self, pattern: re.Pattern[str]) -> list[str]:
        return [path for path in self.files if pattern.search(path)]

    def text(self, path: str | None) -> str | None:
        if path is None:
            return None
        if path not in self._text_cache:
            self._text_cache[path] = read_text_file(self.root / path)
        return self._text_cache[path]


# --- Gathering ---------------------------------------------------------------------------------


def build_context(path: Path) -> RepoContext:
    root = git_root(path)
    if root is not None:
        tracked = [p for p in run_git(["ls-files", "-z"], root).split("\0") if p]
        tags = [t for t in run_git(["tag", "--list"], root).splitlines() if t]
        return RepoContext(root, tracked[:MAX_FILES], is_git=True, tags=tags)
    return RepoContext(path, _walk(path), is_git=False)


def _walk(root: Path) -> list[str]:
    files = []
    for candidate in sorted(root.rglob("*")):
        relative = candidate.relative_to(root)
        if any(part in SKIPPED_DIRECTORIES for part in relative.parts) or not candidate.is_file():
            continue
        files.append(relative.as_posix())
        if len(files) >= MAX_FILES:
            break
    return files


def detect_ecosystems(ctx: RepoContext) -> list[str]:
    detected = []
    if ctx.find("pom.xml"):
        detected.append("java-maven")
    if ctx.find("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"):
        detected.append("java-gradle")
    if ctx.find("pyproject.toml", "requirements.txt", "setup.py", "setup.cfg", "Pipfile"):
        detected.append("python")
    if ctx.find("package.json"):
        detected.append("node")
    if ctx.matching(re.compile(r"(^|/)Dockerfile(\.[\w-]+)?$|\.dockerfile$")):
        detected.append("docker")
    if ctx.matching(re.compile(r"\.tf$")):
        detected.append("terraform")
    if ctx.matching(re.compile(r"(^|/)migrations?/[^/]*\.sql$")):
        detected.append("sql-migrations")
    return detected


# --- Checks ------------------------------------------------------------------------------------


def check_docs(ctx: RepoContext) -> list[Finding]:
    readme = ctx.find("README.md", "README.rst", "README.txt", "README")
    if readme is None:
        findings = [Finding("error", "readme-missing", "No README.", hint="Start from assets/repo-template/README.md.")]
    else:
        findings = _check_readme(readme, ctx.text(readme) or "")
    if ctx.find("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING") is None:
        findings.append(
            Finding(
                "warning",
                "license-missing",
                "No LICENSE file: nobody may legally reuse the code.",
                hint="Choose one with the owner (MIT or Apache-2.0 suit most portfolio projects).",
            )
        )
    return (
        findings
        + _check_readme_commands(ctx, readme)
        + _check_doc_links(ctx)
        + _check_project_files(ctx)
        + _check_changelog(ctx)
    )


def _check_readme_commands(ctx: RepoContext, readme: str | None) -> list[Finding]:
    if readme is None or not MARKDOWN_FILE.search(readme):
        return []
    missing = [f"{readme}:{line} -> {name}" for line, name in missing_command_files(ctx.text(readme) or "", ctx.exists)]
    if not missing:
        return []
    return [
        Finding(
            "warning",
            "readme-command-path",
            f"{len(missing)} README command(s) use repository files that don't exist.",
            _examples(missing),
            "Fix the command or add the file: a quick start that fails loses the reader.",
        )
    ]


def _check_doc_links(ctx: RepoContext) -> list[Finding]:
    broken = [
        f"{path}:{line} -> {target}"
        for path in ctx.matching(MARKDOWN_FILE)
        if not TEMPLATE_DIRECTORY.search(path)
        for line, target in broken_links(path, ctx.text(path) or "", ctx.exists)
    ]
    if not broken:
        return []
    return [
        Finding(
            "warning",
            "doc-broken-link",
            f"{len(broken)} relative link(s) in Markdown point at files that don't exist.",
            _examples(broken),
            "Fix or remove them; renamed and deleted files leave links like these behind.",
        )
    ]


def _check_project_files(ctx: RepoContext) -> list[Finding]:
    findings = [
        Finding("info", check, message, hint="Templates are in assets/repo-template/ (stored without leading dots).")
        for check, candidates, message in OPTIONAL_PROJECT_FILES
        if ctx.find(*candidates) is None
    ]
    if not ctx.matching(re.compile(r"^\.github/ISSUE_TEMPLATE/")):
        findings.append(
            Finding(
                "info",
                "issue-templates-missing",
                "No issue templates.",
                hint="Copy assets/repo-template/github/ISSUE_TEMPLATE/ to .github/ISSUE_TEMPLATE/.",
            )
        )
    return findings


def _check_changelog(ctx: RepoContext) -> list[Finding]:
    if ctx.find("CHANGELOG.md", "CHANGELOG", "CHANGES.md", "HISTORY.md") is not None:
        return []
    tagged = bool(ctx.tags)
    return [
        Finding(
            "warning" if tagged else "info",
            "changelog-missing",
            "No CHANGELOG.md" + (" although releases are tagged." if tagged else "."),
            hint="Keep a Changelog format: assets/repo-template/CHANGELOG.md.",
        )
    ]


def _check_readme(path: str, text: str) -> list[Finding]:
    findings = []
    content_lines = [line for line in text.splitlines() if line.strip()]
    if len(content_lines) < 25:
        findings.append(
            Finding(
                "warning",
                "readme-short",
                f"README has only {len(content_lines)} non-empty lines.",
                path,
                "Cover what it is, why, quick start, configuration, tests and architecture.",
            )
        )
    headings = " ".join(line.lower() for line in text.splitlines() if line.lstrip().startswith("#"))
    expected = (
        (
            "warning",
            r"install|getting started|quick ?start|setup|set up|running|run locally|usage",
            "how to install and run it",
        ),
        ("warning", r"\btest", "how to run the tests"),
        ("info", r"architecture|design|how it works|overview", "an architecture or design overview"),
    )
    for severity, pattern, description in expected:
        if not re.search(pattern, headings):
            findings.append(Finding(severity, "readme-section", f"README has no section on {description}.", path))
    badges = len(re.findall(r"!\[[^\]]*\]\([^)]*(?:shields\.io|badge)[^)]*\)", text))
    if badges > 10:
        findings.append(
            Finding(
                "info",
                "readme-badges",
                f"{badges} badges: a badge wall adds noise.",
                path,
                "Keep the few that carry information (CI, licence, release).",
            )
        )
    return findings


def check_hygiene(ctx: RepoContext, ecosystems: Sequence[str]) -> list[Finding]:
    gitignore = ctx.find(".gitignore")
    if gitignore is None:
        findings = [
            Finding(
                "error",
                "gitignore-missing",
                "No .gitignore.",
                hint="Start from github/gitignore templates plus assets/repo-template/gitignore.",
            )
        ]
    else:
        findings = _check_gitignore_gaps(ctx.text(gitignore) or "", ecosystems)
    return findings + _check_tracked_paths(ctx.files) + _check_template_names(ctx.files) + _check_large_files(ctx)


def _check_tracked_paths(files: Sequence[str]) -> list[Finding]:
    by_reason: dict[tuple[str, str], list[str]] = defaultdict(list)
    for path in files:
        reason = forbidden_path_reason(path)
        if reason is not None:
            by_reason[reason].append(path)
    return [
        Finding(
            severity,
            "tracked-forbidden",
            f"{len(paths)} tracked file(s) that should not be: {why}.",
            _examples(paths),
            "git rm --cached <path>, add a .gitignore rule, and rotate anything secret.",
        )
        for (severity, why), paths in sorted(by_reason.items())
    ]


def _check_template_names(files: Sequence[str]) -> list[Finding]:
    return [finding for finding in map(undotted_template_finding, files) if finding is not None]


def _check_large_files(ctx: RepoContext) -> list[Finding]:
    findings = []
    for path in ctx.files:
        try:
            size = (ctx.root / path).stat().st_size
        except OSError:
            continue  # tracked by git but deleted from the work tree: nothing to measure
        if size > LARGE_TRACKED_FILE_BYTES:
            findings.append(
                Finding(
                    "warning",
                    "large-file",
                    f"Large tracked file ({size / 1_000_000:.1f} MB).",
                    path,
                    "Use Git LFS or an artefact store for large binaries.",
                )
            )
    return findings


def _check_gitignore_gaps(gitignore: str, ecosystems: Sequence[str]) -> list[Finding]:
    rules = {
        line.strip().lstrip("/").rstrip("/")
        for line in gitignore.splitlines()
        if line.strip() and not line.startswith("#")
    }
    required: dict[str, list[tuple[str, ...]]] = {
        "any": [(".env", ".env*", "*.env")],
        "java-maven": [("target",)],
        "java-gradle": [("build",), (".gradle",)],
        "python": [("__pycache__", "*.pyc", "*.py[cod]"), (".venv", "venv", ".venv*")],
        "node": [("node_modules",)],
        "terraform": [(".terraform", ".terraform*"), ("*.tfstate", "*.tfstate*", "*.tfstate.*")],
    }
    missing = []
    for ecosystem in ["any", *ecosystems]:
        for alternatives in required.get(ecosystem, []):
            if not rules.intersection(alternatives):
                missing.append(alternatives[0])
    if not missing:
        return []
    return [Finding("warning", "gitignore-gaps", f".gitignore does not ignore: {', '.join(missing)}.", ".gitignore")]


def scan_files(ctx: RepoContext) -> list[Finding]:
    """One pass over every tracked text file: secrets, leftovers and code red flags."""
    secrets: list[Finding] = []
    grouped: GroupedLocations = defaultdict(list)
    for path in ctx.files:
        text = None if NOT_SCANNED_FOR_CODE.search(path) else ctx.text(path)
        if text is None:
            continue
        secrets += _scan_every_line(path, text, grouped)
        if Path(path).suffix.lower() in SOURCE_SUFFIXES:
            _scan_source_lines(path, text, grouped)
            _scan_source_content(path, text, grouped)
    return secrets[:MAX_SECRET_FINDINGS] + _summarize(grouped)


def _scan_every_line(path: str, text: str, grouped: GroupedLocations) -> list[Finding]:
    """Check any text file for secrets, conflict markers and template leftovers; return the secrets."""
    secrets = []
    holds_templates = bool(TEMPLATE_DIRECTORY.search(path))
    for number, line in enumerate(text.splitlines(), start=1):
        location = f"{path}:{number}"
        silenced = suppressed_checks(line)
        for kind, severity, masked in [] if "secret" in silenced else find_secrets(line):
            secrets.append(
                Finding(
                    severity,
                    "tracked-secret",
                    f"Possible {kind} ({masked}).",
                    location,
                    "Rotate it if it was ever real, remove it, and load it from the environment.",
                )
            )
        if CONFLICT_MARKER.match(line):
            grouped[("error", "conflict-marker", "Unresolved merge conflict markers.")].append(location)
        if TEMPLATE_LEFTOVER.search(line) and not holds_templates and "template-leftover" not in silenced:
            grouped[("error", "template-leftover", "Template placeholders or TEMPLATE comments left in files.")].append(
                location
            )
    return secrets


def _scan_source_lines(path: str, text: str, grouped: GroupedLocations) -> None:
    for number, line in enumerate(text.splitlines(), start=1):
        for finding in line_findings(path, number, line):
            if finding.check not in CHECKED_FOR_EVERY_FILE:
                grouped[(finding.severity, finding.check, finding.message)].append(f"{path}:{number}")


def _scan_source_content(path: str, text: str, grouped: GroupedLocations) -> None:
    suffix = Path(path).suffix.lower()
    for finding in content_findings(path, text):
        grouped[(finding.severity, finding.check, finding.message)].append(finding.location)
    for rule in REPO_RULES:
        if not rule.applies_to(suffix):
            continue
        for match in rule.pattern.finditer(text):
            if rule.check in suppressed_checks(line_at(text, match.start())):
                continue
            line_number = text.count("\n", 0, match.start()) + 1
            grouped[(rule.severity, rule.check, rule.message)].append(f"{path}:{line_number}")


def _summarize(grouped: GroupedLocations) -> list[Finding]:
    findings = []
    for (severity, check, message), locations in grouped.items():
        count = len(locations)
        findings.append(
            Finding(severity, check, f"{message} ({count} occurrence{'s' if count != 1 else ''})", _examples(locations))
        )
    return findings


def check_ci(ctx: RepoContext) -> list[Finding]:
    workflows = ctx.matching(re.compile(r"^\.github/workflows/[^/]+\.ya?ml$"))
    if not workflows:
        other = ctx.find(
            ".gitlab-ci.yml", "Jenkinsfile", ".circleci/config.yml", "azure-pipelines.yml", "bitbucket-pipelines.yml"
        )
        if other:
            return [Finding("info", "ci-other", f"Non-GitHub CI found ({other}); GitHub Actions checks skipped.")]
        return [
            Finding(
                "warning",
                "ci-missing",
                "No CI workflow: nothing checks changes before they merge.",
                hint="Copy one of assets/repo-template/github/workflows/ to .github/workflows/ci.yml.",
            )
        ]
    has_lockfile = ctx.find(".github/workflows/actions.lock") is not None
    findings = []
    for workflow in workflows:
        findings += _check_workflow(workflow, ctx.text(workflow) or "", has_lockfile)
    return findings


def _check_workflow(path: str, text: str, has_lockfile: bool) -> list[Finding]:
    lines = text.splitlines()
    return (
        _check_workflow_settings(path, text)
        + _check_workflow_actions(path, lines, has_lockfile)
        + _check_script_injection(path, lines)
    )


def _check_workflow_settings(path: str, text: str) -> list[Finding]:
    findings = []
    if not re.search(r"^permissions\s*:", text, re.MULTILINE):
        findings.append(
            Finding(
                "warning",
                "workflow-permissions",
                "No top-level permissions block.",
                path,
                "Add 'permissions: contents: read' and widen per job only where needed.",
            )
        )
    if re.search(r"\bpull_request_target\b", text):
        findings.append(
            Finding(
                "warning",
                "workflow-pull-request-target",
                "pull_request_target runs with secrets; never check out untrusted PR code in it.",
                path,
            )
        )
    if text.count("runs-on:") > text.count("timeout-minutes:"):
        findings.append(Finding("info", "workflow-timeout", "Some jobs have no timeout-minutes.", path))
    return findings


def _check_workflow_actions(path: str, lines: list[str], has_lockfile: bool) -> list[Finding]:
    findings = []
    for number, line in enumerate(lines, start=1):
        uses = USES_LINE.match(line)
        if uses is None:
            continue
        reference, location = uses.group(1), f"{path}:{number}"
        findings += _check_action_reference(reference, location, has_lockfile)
        step = "\n".join(lines[number : number + 8])
        if reference.startswith("actions/checkout@") and not re.search(r"persist-credentials:\s*false", step):
            findings.append(
                Finding(
                    "info",
                    "workflow-persist-credentials",
                    "actions/checkout without persist-credentials: false.",
                    location,
                )
            )
    return findings


def _check_script_injection(path: str, lines: list[str]) -> list[Finding]:
    return [
        Finding(
            "warning",
            "workflow-script-injection",
            "Untrusted GitHub context interpolated directly into a run script.",
            f"{path}:{number}",
            "Pass it through env: and reference the variable, quoted.",
        )
        for number, script in _run_blocks(lines)
        if UNTRUSTED_CONTEXT.search(script)
    ]


def _check_action_reference(reference: str, location: str, has_lockfile: bool) -> list[Finding]:
    if reference.startswith("./"):
        return []
    if reference.startswith("docker://"):
        if "@sha256:" in reference:
            return []
        return [
            Finding("info", "workflow-unpinned-action", f"Docker action not pinned by digest: {reference}.", location)
        ]
    action, _, ref = reference.partition("@")
    if re.fullmatch(r"[0-9a-f]{40}", ref):
        return []
    if has_lockfile:
        return []
    first_party = action.split("/")[0] in {"actions", "github"}
    severity = "info" if first_party else "warning"
    return [
        Finding(
            severity,
            "workflow-unpinned-action",
            f"{action}@{ref or '?'} is not pinned to a commit SHA.",
            location,
            "Pin to the full 40-character SHA with a version comment, or adopt a workflow lockfile.",
        )
    ]


def _run_blocks(lines: list[str]) -> Iterable[tuple[int, str]]:
    """Yield (line number, script text) for each run: step, inline or block style."""
    index = 0
    while index < len(lines):
        match = re.match(r"^\s*(?:-\s*)?run:\s*(?P<rest>.*)$", lines[index])
        if not match:
            index += 1
            continue
        start, key_column = index + 1, lines[index].index("run:")
        rest = match.group("rest").strip()
        if rest and not rest.startswith(("|", ">")):
            yield start, rest
            index += 1
            continue
        block = []
        index += 1
        while index < len(lines) and (not lines[index].strip() or _indentation(lines[index]) > key_column):
            block.append(lines[index])
            index += 1
        yield start, "\n".join(block)


def _indentation(line: str) -> int:
    return len(line) - len(line.lstrip())


def check_dependency_automation(ctx: RepoContext) -> list[Finding]:
    dependabot = ctx.find(".github/dependabot.yml", ".github/dependabot.yaml")
    renovate = ctx.find(
        "renovate.json",
        "renovate.json5",
        ".github/renovate.json",
        ".github/renovate.json5",
        ".renovaterc",
        ".renovaterc.json",
    )
    if dependabot is None and renovate is None:
        return [
            Finding(
                "warning",
                "dependency-updates-missing",
                "No Dependabot or Renovate configuration.",
                hint="Copy assets/repo-template/github/dependabot.yml to .github/dependabot.yml.",
            )
        ]
    if (
        dependabot
        and ctx.matching(re.compile(r"^\.github/workflows/"))
        and "github-actions" not in (ctx.text(dependabot) or "")
    ):
        return [
            Finding(
                "info",
                "dependabot-actions",
                "Dependabot does not update GitHub Actions.",
                dependabot,
                "Add the github-actions ecosystem so action pins stay current.",
            )
        ]
    return []


def check_java(ctx: RepoContext, ecosystems: Sequence[str]) -> list[Finding]:
    findings = []
    if "java-maven" in ecosystems:
        findings += _check_maven(ctx)
    if "java-gradle" in ecosystems:
        findings += _check_gradle(ctx)
    if not ctx.matching(re.compile(r"(^|/)src/test/")):
        findings.append(
            Finding(
                "warning",
                "tests-missing",
                "No tests under src/test/.",
                hint="Add JUnit tests; integration tests with Testcontainers for database code.",
            )
        )
    return findings


def _check_maven(ctx: RepoContext) -> list[Finding]:
    findings = []
    if ctx.find("mvnw") is None or ctx.find(".mvn/wrapper/maven-wrapper.properties") is None:
        findings.append(
            Finding(
                "warning",
                "maven-wrapper-missing",
                "No Maven Wrapper (mvnw, .mvn/wrapper/).",
                hint="Run `mvn wrapper:wrapper` and commit the result.",
            )
        )
    return findings + _check_pom(ctx.text(ctx.find("pom.xml")) or "")


def _check_gradle(ctx: RepoContext) -> list[Finding]:
    findings = []
    if ctx.find("gradlew") is None or ctx.find("gradle/wrapper/gradle-wrapper.properties") is None:
        findings.append(
            Finding(
                "warning",
                "gradle-wrapper-missing",
                "No Gradle Wrapper (gradlew, gradle/wrapper/).",
                hint="Run `gradle wrapper` and commit the result.",
            )
        )
    build = ctx.text(ctx.find("build.gradle", "build.gradle.kts")) or ""
    if re.search(r"[\"'][\w.\-]+:[\w.\-]+:[^\"']*\+[\"']|latest\.(release|integration)", build):
        findings.append(
            Finding(
                "warning",
                "dynamic-versions",
                "Dynamic dependency versions (+ or latest.*).",
                "build.gradle",
                "Pin exact versions for reproducible builds.",
            )
        )
    return findings


def _check_pom(pom: str) -> list[Finding]:
    return _check_pom_build(pom) + _check_pom_dependency_versions(pom)


def _check_pom_build(pom: str) -> list[Finding]:
    findings = []
    if not re.search(r"spotless|checkstyle|spotbugs|pmd|error[_-]?prone|jacoco", pom, re.IGNORECASE):
        findings.append(
            Finding(
                "info",
                "java-quality-plugins",
                "No formatter, static analysis or coverage plugin in pom.xml.",
                "pom.xml",
                "Consider Spotless, SpotBugs/Error Prone and JaCoCo.",
            )
        )
    release = re.search(r"<(?:maven\.compiler\.release|release)>\s*(\d+)\s*<", pom)
    if release is None and re.search(r"<maven\.compiler\.(source|target)>", pom):
        findings.append(
            Finding(
                "info",
                "java-release",
                "Uses maven.compiler.source/target instead of release.",
                "pom.xml",
                "Set maven.compiler.release so the code compiles against the right platform API.",
            )
        )
    elif release is not None and int(release.group(1)) < 17:
        findings.append(
            Finding(
                "info",
                "java-release",
                f"Targets Java {release.group(1)}.",
                "pom.xml",
                "Current libraries (JUnit 6 included) need Java 17+; new work should use the current LTS.",
            )
        )
    return findings


def _check_pom_dependency_versions(pom: str) -> list[Finding]:
    findings = []
    for dependency in re.findall(r"<dependency>(.*?)</dependency>", pom, re.DOTALL):
        version = re.search(r"<version>\s*([^<]+?)\s*</version>", dependency)
        if version is None:
            continue  # managed by a BOM or parent
        value = version.group(1)
        if value.startswith(("[", "(")):
            findings.append(
                Finding(
                    "warning", "version-range", f"Dependency version range {value}.", "pom.xml", "Pin exact versions."
                )
            )
        elif value.endswith("-SNAPSHOT"):
            findings.append(
                Finding(
                    "warning",
                    "snapshot-dependency",
                    f"SNAPSHOT dependency {value}.",
                    "pom.xml",
                    "Depend on released versions.",
                )
            )
    return findings


def check_python(ctx: RepoContext) -> list[Finding]:
    pyproject = ctx.text(ctx.find("pyproject.toml")) or ""
    tooling = pyproject + _automation_text(ctx)  # tools may be configured, installed or only run in CI
    findings = []
    if not _python_dependencies_locked(ctx):
        findings.append(
            Finding(
                "warning",
                "python-unlocked",
                "Python dependencies are not locked.",
                hint="Use uv (uv lock) or pin exact versions with hashes.",
            )
        )
    if not re.search(r"\b(ruff|flake8|pylint)\b", tooling) and ctx.find("ruff.toml", ".ruff.toml", ".flake8") is None:
        findings.append(
            Finding("info", "python-linter-missing", "No Python linter configured.", hint="Configure Ruff.")
        )
    if not re.search(r"\b(mypy|pyright)\b", tooling) and ctx.find("mypy.ini", "pyrightconfig.json") is None:
        findings.append(
            Finding(
                "info", "python-typecheck-missing", "No type checker configured.", hint="Run mypy or pyright in CI."
            )
        )
    if not ctx.matching(re.compile(r"(^|/)tests?/|(^|/)test_[^/]+\.py$|_test\.py$")):
        findings.append(
            Finding("warning", "tests-missing", "No Python tests found.", hint="Add pytest tests under tests/.")
        )
    if "requires-python" not in pyproject and ctx.find(".python-version") is None:
        findings.append(
            Finding(
                "info",
                "python-version-unpinned",
                "Python version not declared.",
                hint="Add requires-python to pyproject.toml and a .python-version file.",
            )
        )
    return findings


def _automation_text(ctx: RepoContext) -> str:
    """Pre-commit and workflow configuration, where tools are often wired up without their own config file."""
    paths = [ctx.find(".pre-commit-config.yaml"), *ctx.matching(re.compile(r"^\.github/workflows/[^/]+\.ya?ml$"))]
    return "\n".join(ctx.text(path) or "" for path in paths if path)


def _python_dependencies_locked(ctx: RepoContext) -> bool:
    if ctx.find("uv.lock", "poetry.lock", "pdm.lock", "Pipfile.lock") is not None:
        return True
    requirements = ctx.matching(re.compile(r"(^|/)requirements[\w.-]*\.txt$"))
    return bool(requirements) and all(_requirements_pinned(ctx.text(path) or "") for path in requirements)


def _requirements_pinned(text: str) -> bool:
    requirement_lines = [line.split("#")[0].strip() for line in text.splitlines()]
    requirement_lines = [line for line in requirement_lines if line and not line.startswith("-")]
    return bool(requirement_lines) and all("==" in line for line in requirement_lines)


def check_node(ctx: RepoContext) -> list[Finding]:
    findings = []
    if ctx.find("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb") is None:
        findings.append(
            Finding(
                "error",
                "node-lockfile-missing",
                "No lockfile next to package.json.",
                hint="Commit the package manager's lockfile and install with npm ci in CI.",
            )
        )
    try:
        manifest = json.loads(ctx.text(ctx.find("package.json")) or "{}")
    except json.JSONDecodeError as error:
        return findings + [
            Finding("error", "package-json-invalid", f"package.json is not valid JSON: {error}.", "package.json")
        ]
    scripts = manifest.get("scripts", {}) if isinstance(manifest, dict) else {}
    test_script = scripts.get("test", "")
    if not test_script or "no test specified" in test_script:
        findings.append(Finding("warning", "tests-missing", "No real npm test script.", "package.json"))
    if "lint" not in scripts:
        findings.append(Finding("info", "node-lint-missing", "No npm lint script.", "package.json"))
    if "engines" not in manifest and ctx.find(".nvmrc", ".node-version") is None:
        findings.append(
            Finding(
                "info", "node-version-unpinned", "Node.js version not pinned.", hint="Add .nvmrc and an engines field."
            )
        )
    tsconfig = ctx.find("tsconfig.json")
    if tsconfig and not re.search(r"\"strict\"\s*:\s*true", ctx.text(tsconfig) or ""):
        findings.append(Finding("warning", "typescript-not-strict", "TypeScript strict mode is off.", tsconfig))
    return findings


def check_docker(ctx: RepoContext) -> list[Finding]:
    findings = []
    for dockerfile in ctx.matching(re.compile(r"(^|/)Dockerfile(\.[\w-]+)?$|\.dockerfile$")):
        text = ctx.text(dockerfile) or ""
        findings += _check_dockerfile(dockerfile, text)
        directory = str(Path(dockerfile).parent)
        ignore = ".dockerignore" if directory == "." else f"{directory}/.dockerignore"
        if ctx.find(ignore, ".dockerignore") is None:
            findings.append(
                Finding(
                    "warning",
                    "dockerignore-missing",
                    "No .dockerignore: secrets and build output may enter the image.",
                    dockerfile,
                )
            )
    return findings


def _check_dockerfile(path: str, text: str) -> list[Finding]:
    images = _external_base_images(text)
    findings = [
        Finding(
            "warning",
            "docker-unpinned-image",
            f"Base image '{image}' is not pinned to a version.",
            f"{path}:{number}",
            "Pin an exact tag, and a digest for production.",
        )
        for number, image in images
        if _is_unpinned(image)
    ]
    findings += [
        Finding(rule.severity, rule.check, rule.message, f"{path}:{number}", rule.hint)
        for number, line in enumerate(text.splitlines(), start=1)
        for rule in DOCKERFILE_LINE_RULES
        if rule.matches_line(line)
    ]
    final_image = images[-1][1] if images else ""
    if not re.search(r"^\s*USER\s+\S", text, re.MULTILINE | re.IGNORECASE) and "nonroot" not in final_image:
        findings.append(
            Finding(
                "warning",
                "docker-root-user",
                "The image runs as root (no USER instruction).",
                path,
                "Create an unprivileged user and switch to it with USER.",
            )
        )
    return findings


def _external_base_images(text: str) -> list[tuple[int, str]]:
    """(line number, image) for every FROM that pulls an image rather than reusing a build stage."""
    stages: set[str] = set()
    images = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = FROM_LINE.match(line)
        if match is None:
            continue
        image, alias = match.group("image"), match.group("alias")
        if image.lower() not in stages:
            images.append((number, image))
        if alias:
            stages.add(alias.lower())
    return images


def _is_unpinned(image: str) -> bool:
    if image == "scratch" or "$" in image or "@sha256:" in image:
        return False
    tag = image.rsplit("/", 1)[-1].partition(":")[2]
    return not tag or tag == "latest"


def check_terraform(ctx: RepoContext) -> list[Finding]:
    findings = []
    if ctx.find(".terraform.lock.hcl") is None and not ctx.matching(re.compile(r"(^|/)\.terraform\.lock\.hcl$")):
        findings.append(
            Finding(
                "info",
                "terraform-lock-missing",
                "No .terraform.lock.hcl committed.",
                hint="Commit the provider lock file for reproducible plans.",
            )
        )
    if not any("required_version" in (ctx.text(path) or "") for path in ctx.matching(re.compile(r"\.tf$"))):
        findings.append(
            Finding("info", "terraform-version-unpinned", "No required_version constraint in the Terraform code.")
        )
    return findings


def check_migrations(ctx: RepoContext) -> list[Finding]:
    migrations = ctx.matching(re.compile(r"(^|/)migrations?/[^/]*\.sql$"))
    if not any(re.match(r"V\d", Path(path).name) for path in migrations):
        return []
    misnamed = [
        path
        for path in migrations
        if not re.fullmatch(r"(V\d+(?:[._]\d+)*__[A-Za-z0-9_]+|R__[A-Za-z0-9_]+)\.sql", Path(path).name)
    ]
    if not misnamed:
        return []
    return [
        Finding(
            "info",
            "migration-naming",
            f"{len(misnamed)} migration file(s) don't follow V<version>__<description>.sql.",
            _examples(misnamed),
        )
    ]


def check_git(ctx: RepoContext, commit_limit: int) -> list[Finding]:
    if not ctx.is_git:
        return [Finding("warning", "not-git", "Not a git repository.")]
    try:
        commit_count = int(run_git(["rev-list", "--count", "HEAD"], ctx.root).strip())
    except (GitError, ValueError):
        return [Finding("info", "git-empty", "The repository has no commits yet.")]
    return (
        _check_repository_state(ctx, commit_count)
        + _check_commit_messages(ctx.root, commit_limit)
        + _check_activity(ctx.root)
        + _check_first_commit(ctx.root)
    )


def _check_repository_state(ctx: RepoContext, commit_count: int) -> list[Finding]:
    findings = []
    if _default_branch(ctx.root) == "master":
        findings.append(
            Finding(
                "info",
                "default-branch",
                "The default branch is 'master'.",
                hint="'main' is the modern default; rename only with the owner's agreement.",
            )
        )
    if run_git(["status", "--porcelain"], ctx.root).strip():
        findings.append(Finding("info", "uncommitted-changes", "The working tree has uncommitted changes."))
    if not ctx.tags and commit_count >= 30:
        findings.append(
            Finding(
                "info",
                "no-tags",
                f"{commit_count} commits and no release tags.",
                hint="Tag releases with SemVer (vX.Y.Z) and publish GitHub Releases.",
            )
        )
    return findings


def _check_activity(root: Path) -> list[Finding]:
    last_commit = int(run_git(["log", "-1", "--format=%ct"], root).strip() or 0)
    idle_days = int((time.time() - last_commit) / 86400)
    if idle_days <= STALE_AFTER_DAYS:
        return []
    return [
        Finding(
            "info",
            "stale",
            f"No commits for {idle_days} days.",
            hint="Add a status line to the README, or archive the repository.",
        )
    ]


def _check_first_commit(root: Path) -> list[Finding]:
    roots = run_git(["rev-list", "--max-parents=0", "HEAD"], root).split()
    if not roots:
        return []
    listing = run_git(["diff-tree", "--no-commit-id", "--name-only", "-r", "--root", roots[-1]], root)
    file_count = len([name for name in listing.splitlines() if name])
    if file_count <= 100:
        return []
    return [
        Finding(
            "info",
            "initial-dump",
            f"The first commit adds {file_count} files at once.",
            hint="History can't show how the project was built; keep future commits small.",
        )
    ]


def _default_branch(root: Path) -> str:
    try:
        return run_git(["symbolic-ref", "--short", "refs/remotes/origin/HEAD"], root).strip().split("/", 1)[-1]
    except GitError:
        return current_branch(root)


def _check_commit_messages(root: Path, limit: int) -> list[Finding]:
    linter = import_commit_linter()
    output = run_git(["log", "--no-merges", f"-n{limit}", "--format=%h%x1f%B%x1e"], root)
    records = [record.strip("\n").partition("\x1f") for record in output.split("\x1e") if record.strip()]
    if not records:
        return []
    failing, attributed = [], 0
    for sha, _, body in records:
        message = linter.clean_message(body, strip_comments=False)
        if any(problem.is_error for problem in linter.lint_message(message)):
            failing.append(f"{sha} {message.splitlines()[0][:50] if message else ''}")
        trailer_lines = message.splitlines()[1:]
        if any(pattern.search(line) for line in trailer_lines for pattern in linter.AI_ATTRIBUTION_PATTERNS):
            attributed += 1
    findings = []
    conformance = 1 - len(failing) / len(records)
    if failing:
        severity = "warning" if conformance < COMMIT_CONFORMANCE_TARGET else "info"
        findings.append(
            Finding(
                severity,
                "commit-messages",
                f"{len(failing)} of the last {len(records)} commit messages break Conventional Commits "
                f"({conformance:.0%} conform).",
                _examples(failing),
                "Follow the convention from now on; don't rewrite published history.",
            )
        )
    if attributed:
        findings.append(
            Finding(
                "info",
                "ai-attribution",
                f"{attributed} recent commit(s) carry AI attribution lines.",
                hint="Fine if the owner chose it; the owner's standing rule is to ask first.",
            )
        )
    return findings


def check_github(ctx: RepoContext) -> list[Finding]:
    """Remote checks through the gh CLI. Every failure degrades to an informational note."""
    try:
        remote = run_git(["remote", "get-url", "origin"], ctx.root).strip()
    except GitError:
        return [Finding("info", "github-skipped", "No 'origin' remote; GitHub checks skipped.")]
    match = GITHUB_URL.search(remote)
    if match is None:
        return [Finding("info", "github-skipped", f"Origin is not on github.com ({remote}); GitHub checks skipped.")]
    slug = f"{match.group('owner')}/{match.group('name')}"
    repository = _gh_json(
        ["repo", "view", slug, "--json", "description,homepageUrl,repositoryTopics,isPrivate,defaultBranchRef"]
    )
    if repository is None:
        return [Finding("info", "github-skipped", "Couldn't query GitHub (is gh installed and authenticated?).")]
    return (
        _check_github_metadata(slug, repository)
        + _check_branch_protection(slug, repository)
        + _check_dependabot_alerts(slug)
    )


def _check_github_metadata(slug: str, repository: dict) -> list[Finding]:
    findings = []
    if not repository.get("description"):
        findings.append(
            Finding(
                "warning",
                "github-description",
                "The repository has no description.",
                slug,
                "Add a one-line description in the About panel.",
            )
        )
    if not repository.get("repositoryTopics"):
        findings.append(Finding("info", "github-topics", "No topics.", slug, "Add topics for the stack and domain."))
    if not repository.get("homepageUrl"):
        findings.append(Finding("info", "github-homepage", "No website or demo link.", slug))
    return findings


def _check_branch_protection(slug: str, repository: dict) -> list[Finding]:
    branch = (repository.get("defaultBranchRef") or {}).get("name", "main")
    branch_info = _gh_json(["api", f"repos/{slug}/branches/{branch}"]) or {}
    rules = _gh_json(["api", f"repos/{slug}/rules/branches/{branch}"]) or []
    if branch_info.get("protected") or rules:
        return []
    plan_note = " Rulesets on private repositories need a paid plan." if repository.get("isPrivate") else ""
    return [
        Finding(
            "warning",
            "github-branch-protection",
            f"'{branch}' is not protected.{plan_note}",
            slug,
            "Add a ruleset: require PRs and status checks, block force-pushes and deletion.",
        )
    ]


def _check_dependabot_alerts(slug: str) -> list[Finding]:
    completed = subprocess.run(
        ["gh", "api", f"repos/{slug}/vulnerability-alerts", "--silent"], capture_output=True, check=False
    )
    if completed.returncode == 0:
        return []
    return [
        Finding(
            "info",
            "github-dependabot-alerts",
            "Couldn't confirm Dependabot alerts are enabled.",
            slug,
            "Enable them under Settings, Advanced Security.",
        )
    ]


def _gh_json(args: Sequence[str]):
    try:
        completed = subprocess.run(
            ["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    try:
        return json.loads(completed.stdout or "null")
    except json.JSONDecodeError:
        return None


def _examples(items: Sequence[str]) -> str:
    shown = ", ".join(items[:MAX_EXAMPLES])
    return shown + (f" (+{len(items) - MAX_EXAMPLES} more)" if len(items) > MAX_EXAMPLES else "")


# --- Entry point -------------------------------------------------------------------------------


def run_checks(ctx: RepoContext, ecosystems: Sequence[str], args: argparse.Namespace) -> list[Finding]:
    checks: list[Callable[[], list[Finding]]] = [
        lambda: check_docs(ctx),
        lambda: check_hygiene(ctx, ecosystems),
        lambda: scan_files(ctx),
        lambda: check_ci(ctx),
        lambda: check_dependency_automation(ctx),
        lambda: check_git(ctx, args.commits),
    ]
    if "java-maven" in ecosystems or "java-gradle" in ecosystems:
        checks.append(lambda: check_java(ctx, ecosystems))
    if "python" in ecosystems:
        checks.append(lambda: check_python(ctx))
    if "node" in ecosystems:
        checks.append(lambda: check_node(ctx))
    if "docker" in ecosystems:
        checks.append(lambda: check_docker(ctx))
    if "terraform" in ecosystems:
        checks.append(lambda: check_terraform(ctx))
    if "sql-migrations" in ecosystems:
        checks.append(lambda: check_migrations(ctx))
    if args.github:
        checks.append(lambda: check_github(ctx))
    findings: list[Finding] = []
    for check in checks:
        findings += check()
    return findings


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("path", nargs="?", default=".", help="Repository path (default: current directory).")
    parser.add_argument("--github", action="store_true", help="Also check GitHub settings through the gh CLI.")
    parser.add_argument("--commits", type=int, default=50, help="How many recent commits to lint (default 50).")
    parser.add_argument("--json", action="store_true", help="Print findings as JSON.")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures.")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    path = Path(args.path).resolve()
    if not path.is_dir():
        print(f"repo_audit: {args.path} is not a directory.", file=sys.stderr)
        return 2
    try:
        ctx = build_context(path)
        ecosystems = detect_ecosystems(ctx)
        findings = run_checks(ctx, ecosystems, args)
    except GitError as error:
        print(f"repo_audit: {error}", file=sys.stderr)
        return 2

    title = f"Repository audit: {ctx.root}"
    if args.json:
        print_json_report(title, findings)
    else:
        branch = current_branch(ctx.root) if ctx.is_git else "n/a"
        context_lines = [
            f"Branch: {branch or 'detached'} | Tracked files: {len(ctx.files)} | Tags: {len(ctx.tags)}",
            f"Detected: {', '.join(ecosystems) or 'no known ecosystem'}",
        ]
        print_text_report(title, findings, context_lines)
    return exit_code(findings, strict=args.strict)


if __name__ == "__main__":
    run_cli(main)
