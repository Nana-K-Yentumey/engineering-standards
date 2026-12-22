"""Tests for the engineering-standards scripts. Run: python3 -m unittest discover -s scripts/tests -v"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
SKILL_ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import _docs  # noqa: E402
import _shared  # noqa: E402
import check_commit_msg  # noqa: E402

# Assembled at runtime so this file never contains secret-shaped literals for scanners to flag.
FAKE_AWS_KEY = "AKIA" + "Q7X2M9TPLR4WZ8KD"
FAKE_PASSWORD = "S3cret" + "Pass"
# Fixtures for the detectors. Each names the check it would trip in this repository's own audit.
PLACEHOLDER_LINE = "# {{PROJECT_NAME}}"  # standards: ignore[template-leftover]
PLACEHOLDER_LINK = "docs/{{FILE}}"  # standards: ignore[template-leftover]
TODO_LINE = "// TODO make faster"  # standards: ignore[todo-without-issue]
FOCUSED_TEST_LINE = 'it.only("works", () => {});'  # standards: ignore[focused-test]
DISABLED_TEST_LINE = "@org.junit.jupiter.api.Disabled"  # standards: ignore[skipped-test]


def run_script(name: str, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args], cwd=cwd, capture_output=True, text=True, check=False
    )


def git(repo: Path, *args: str) -> str:
    completed = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return completed.stdout


def new_repo(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "test@example.com")
    git(root, "config", "user.name", "Test")
    return root


def checks(findings: list[dict]) -> set[str]:
    return {finding["check"] for finding in findings}


TEMPLATE_DOT_NAMES = ("github", "editorconfig", "gitattributes", "gitignore", "pre-commit-config.yaml")


def copy_template(destination: Path) -> None:
    """Copy the repository template the way SKILL.md says: restoring each leading dot."""
    shutil.copytree(SKILL_ROOT / "assets" / "repo-template", destination)
    for name in TEMPLATE_DOT_NAMES:
        (destination / name).rename(destination / f".{name}")


class CommitLinterTest(unittest.TestCase):
    def errors(self, message: str) -> list[str]:
        return [f.message for f in check_commit_msg.lint_message(message) if f.is_error]

    def warnings(self, message: str) -> list[str]:
        return [f.message for f in check_commit_msg.lint_message(message) if not f.is_error]

    def test_accepts_well_formed_messages(self) -> None:
        for message in (
            "feat(enrollment): reject enrollment when the session is full",
            "build: upgrade JUnit to 6.0",
            "docs(readme): describe README badges",
            "feat(api)!: return dates as strings\n\nBREAKING CHANGE: enrolledAt is now an ISO string",
            "fix(db): close result sets\n\nThe repository leaked cursors under load.\n\nCloses #57",
        ):
            with self.subTest(message=message):
                self.assertEqual(check_commit_msg.lint_message(message), [])

    def test_rejects_malformed_headers(self) -> None:
        cases = {
            "Fixed bug": "must look like",
            "feat:add login": "space after the colon",
            "feat : add login": "space before the colon",
            "Feat: add login": "lowercase",
            "feature: add login": "Unknown type",
            "feat(): add login": "Empty scope",
            "feat(API): add login": "scope 'API'",
            "feat(api): Add login": "lowercase verb",
            "feat(api): add login.": "full stop",
            "fix(auth):  double space": "exactly one space",
        }
        for message, expected in cases.items():
            with self.subTest(message=message):
                self.assertTrue(any(expected in error for error in self.errors(message)), self.errors(message))

    def test_warns_about_style(self) -> None:
        cases = {
            "feat(api): added login form": "imperative",
            "docs: update": "vague",
            "feat(api)!: drop v1 endpoints": "BREAKING CHANGE",
            "fix(db): close statements\n\nCo-authored-by: Claude <noreply@anthropic.com>": "AI attribution",
            "fixup! feat: add x": "autosquash",
            "feat(students): add csv import and fix date parsing": "joins two actions",
        }
        for message, expected in cases.items():
            with self.subTest(message=message):
                self.assertTrue(any(expected in warning for warning in self.warnings(message)), self.warnings(message))

    def test_one_change_naming_two_things_is_not_flagged(self) -> None:
        for message in (
            "feat(search): add search by name and email",
            "fix(enrollment): fix race between enroll and update",
            "build(deps): upgrade JUnit to 6.0 and Mockito to 5.20",
        ):
            with self.subTest(message=message):
                self.assertEqual(self.warnings(message), [])

    def test_checks_body_layout(self) -> None:
        self.assertTrue(self.errors("fix(db): close statements\nno blank line"))
        long_line = "y" * 120
        self.assertTrue(any("exceed 100" in e for e in self.errors(f"fix(db): close statements\n\n{long_line}")))
        url_line = "See https://example.com/" + "a" * 120
        self.assertEqual(self.errors(f"fix(db): close statements\n\n{url_line}"), [])

    def test_merge_commits_are_ignored(self) -> None:
        self.assertEqual(check_commit_msg.lint_message("Merge branch 'main' into feat/x"), [])

    def test_clean_message_strips_comments_and_verbose_diff(self) -> None:
        scissors = "# ------------------------ >8 ------------------------"
        raw = f"fix: handle nulls\n\nWhy.\n# comment\n{scissors}\ndiff --git a b\n"
        self.assertEqual(check_commit_msg.clean_message(raw, strip_comments=True), "fix: handle nulls\n\nWhy.")

    def test_cli_exit_codes(self) -> None:
        self.assertEqual(run_script("check_commit_msg.py", "-m", "feat(api): add student search").returncode, 0)
        self.assertEqual(run_script("check_commit_msg.py", "-m", "Fixed stuff").returncode, 1)
        self.assertEqual(run_script("check_commit_msg.py", "-m", "docs: update", "--strict").returncode, 1)


class SharedDetectorsTest(unittest.TestCase):
    def test_finds_real_looking_secrets_and_skips_placeholders(self) -> None:
        self.assertEqual(_shared.find_secrets(f'key = "{FAKE_AWS_KEY}"')[0][1], "error")
        self.assertTrue(_shared.find_secrets(f"url=jdbc:postgresql://db/app?user=app&password={FAKE_PASSWORD}"))
        self.assertTrue(_shared.find_secrets(f"spring.datasource.password={FAKE_PASSWORD}"))
        for placeholder in (
            'password = "changeme123"',
            "DB_PASSWORD=${DB_PASSWORD}",
            'api_key = "your-api-key"',
            "password: <set-me>",
        ):
            with self.subTest(line=placeholder):
                self.assertEqual(_shared.find_secrets(placeholder), [])

    def test_inline_suppression_silences_only_the_named_check(self) -> None:
        line = 'System.out.println("x");  // standards: ignore[debug-output] demo output'
        self.assertEqual(_shared.line_findings("App.java", 1, line), [])
        other = 'System.out.println("x");  // standards: ignore[secret]'
        self.assertEqual({f.check for f in _shared.line_findings("App.java", 1, other)}, {"debug-output"})

    def test_code_expressions_are_not_secrets(self) -> None:
        self.assertEqual(_shared.find_secrets("        tokens = list(lexer)"), [])
        self.assertTrue(_shared.find_secrets(f"auth.token={FAKE_PASSWORD}123"))

    def test_masks_secrets(self) -> None:
        self.assertEqual(_shared.mask("S3cretPassword"), "S3cr****")
        self.assertEqual(_shared.mask("short"), "****")

    def test_forbidden_paths(self) -> None:
        self.assertEqual(_shared.forbidden_path_reason(".env")[0], "error")
        self.assertEqual(_shared.forbidden_path_reason("config/.env.production")[0], "error")
        self.assertIsNone(_shared.forbidden_path_reason(".env.example"))
        self.assertIsNone(_shared.forbidden_path_reason(".mvn/wrapper/maven-wrapper.jar"))
        self.assertEqual(_shared.forbidden_path_reason("target/app.jar")[0], "warning")
        self.assertIsNone(_shared.forbidden_path_reason("src/main/java/App.java"))

    def test_template_files_copied_without_their_dot(self) -> None:
        for path in ("gitignore", "editorconfig", "github/workflows/ci.yml", "github/ISSUE_TEMPLATE/bug_report.yml"):
            with self.subTest(path=path):
                finding = _shared.undotted_template_finding(path)
                self.assertIsNotNone(finding)
                self.assertEqual(finding.hint, f"Rename it to .{path}")
        for path in (".gitignore", ".github/workflows/ci.yml", "docs/gitignore", "src/github/workflows/x.yml"):
            with self.subTest(path=path):
                self.assertIsNone(_shared.undotted_template_finding(path))

    def test_template_holds_no_hidden_files(self) -> None:
        # Saved skills drop hidden files, so every template file must have a visible name.
        hidden = list((SKILL_ROOT / "assets").rglob(".*"))
        self.assertEqual(hidden, [])

    def test_line_findings(self) -> None:
        def found(path: str, line: str) -> set[str]:
            return {f.check for f in _shared.line_findings(path, 1, line)}

        self.assertIn("debug-output", found("App.java", 'System.out.println("x");'))
        self.assertIn("todo-without-issue", found("App.java", TODO_LINE))
        self.assertNotIn("todo-without-issue", found("App.java", "// TODO(#42): make faster"))
        self.assertIn("focused-test", found("app.test.ts", FOCUSED_TEST_LINE))
        self.assertIn("skipped-test", found("AppTest.java", DISABLED_TEST_LINE))
        self.assertIn("template-leftover", found("README.md", PLACEHOLDER_LINE))
        self.assertNotIn("template-leftover", found("assets/repo-template/README.md", PLACEHOLDER_LINE))
        self.assertIn("template-leftover", found(".github/ISSUE_TEMPLATE/bug.yml", PLACEHOLDER_LINE))
        self.assertIn("commented-out-code", found("App.java", "// return cache.get(id);"))
        self.assertNotIn("todo-without-issue", found("App.py", 'MESSAGE = "TODO markers need an issue"'))
        self.assertEqual(found("App.java", "// Explains why the cache is warmed before startup"), set())

    def test_content_findings(self) -> None:
        java = "class A {\n  void f() {\n    try { g(); } catch (IOException e) {\n      // ignore\n    }\n  }\n}\n"
        self.assertIn("empty-catch", {f.check for f in _shared.content_findings("A.java", java)})
        self.assertEqual(_shared.content_findings("A.java", java, relevant_lines={1}), [])
        defaulting = "try { return load(); } catch (IOException e) { return null; }"
        self.assertIn("catch-returns-default", {f.check for f in _shared.content_findings("A.java", defaulting)})
        python = "try:\n    run()\nexcept:\n    pass\n"
        self.assertTrue({"bare-except", "empty-catch"} <= {f.check for f in _shared.content_findings("a.py", python)})
        handled = "try:\n    run()\nexcept OSError as error:\n    raise RunError('context') from error\n"
        self.assertEqual(_shared.content_findings("a.py", handled), [])


class SkillFileTest(unittest.TestCase):
    # The Agent Skills specification recommends under 500 lines and 5,000 tokens, and Claude Code
    # keeps only the first 5,000 tokens after compaction. At a cautious 3.5 characters per token:
    MAX_BODY_CHARS = 17_500
    MAX_BODY_LINES = 500

    def setUp(self) -> None:
        text = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.body = text.split("---\n", 2)[2]

    def test_body_stays_within_the_recommended_size(self) -> None:
        self.assertLessEqual(len(self.body), self.MAX_BODY_CHARS)
        self.assertLess(len(self.body.splitlines()), self.MAX_BODY_LINES)

    def test_every_reference_guide_is_listed(self) -> None:
        for guide in (SKILL_ROOT / "references").glob("*.md"):
            with self.subTest(guide=guide.name):
                self.assertIn(guide.name, self.body)


class DocsTest(unittest.TestCase):
    def test_finds_links_outside_code(self) -> None:
        markdown = (
            "See [setup](docs/setup.md#install), ![shot](img/a.png) and [site](https://example.com).\n"
            "`[not a link](missing.md)`\n"
            "```text\n[also not a link](missing.md)\n```\n"
            "[ref]: ../outside.md\n"
            '<img src="img/b.png" alt="b">\n'
        )
        targets = [target for _, target in _docs.markdown_links(markdown)]
        self.assertEqual(
            targets, ["docs/setup.md#install", "img/a.png", "https://example.com", "../outside.md", "img/b.png"]
        )

    def test_link_paths_resolve_like_github(self) -> None:
        self.assertEqual(_docs.link_path("docs/guide.md", "../README.md"), "README.md")
        self.assertEqual(_docs.link_path("docs/guide.md", "/LICENSE"), "LICENSE")
        self.assertEqual(_docs.link_path("README.md", "docs/My%20Guide.md#top"), "docs/My Guide.md")
        for target in ("https://example.com", "#usage", "mailto:a@example.com", PLACEHOLDER_LINK, "../../up.md"):
            with self.subTest(target=target):
                self.assertIsNone(_docs.link_path("README.md", target))

    def test_broken_links(self) -> None:
        markdown = "[ok](CONTRIBUTING.md) [gone](docs/old.md) [folder](docs)\n"
        present = {"CONTRIBUTING.md", "docs"}
        self.assertEqual(_docs.broken_links("README.md", markdown, present.__contains__), [(1, "docs/old.md")])

    def test_readme_commands_that_use_missing_files(self) -> None:
        readme = (
            "```bash\n"
            "git clone https://github.com/owner/repo.git\n"
            "cd repo\n"
            "cp .env.example .env   # then fill it in\n"
            "./mvnw -q verify\n"
            "cd backend && python3 manage.py migrate\n"
            "python3 -m venv .venv\n"
            "```\n"
            "```console\n$ ./present.sh\n./not-a-command-just-output\n```\n"
        )
        present = {"backend", "backend/manage.py", "backend/present.sh"}
        missing = _docs.missing_command_files(readme, present.__contains__)
        self.assertEqual([name for _, name in missing], [".env.example", "./mvnw"])


class PreflightTest(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.repo = new_repo(Path(self.directory.name))
        (self.repo / "README.md").write_text("# Demo\n", encoding="utf-8")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "-q", "-m", "chore: initialize repository")
        git(self.repo, "switch", "-q", "-c", "feat/1-demo")

    def tearDown(self) -> None:
        self.directory.cleanup()

    def preflight(self, *args: str) -> tuple[int, list[dict]]:
        completed = run_script("preflight.py", "--json", *args, cwd=self.repo)
        findings = json.loads(completed.stdout)["findings"] if completed.stdout.startswith("{") else []
        return completed.returncode, findings

    def test_blocks_staged_secret(self) -> None:
        (self.repo / "App.java").write_text(f'class App {{ String key = "{FAKE_AWS_KEY}"; }}\n', encoding="utf-8")
        git(self.repo, "add", "App.java")
        code, findings = self.preflight()
        self.assertEqual(code, 1)
        self.assertIn("secret", checks(findings))

    def test_clean_change_passes(self) -> None:
        (self.repo / "docs.md").write_text("Some documentation.\n", encoding="utf-8")
        git(self.repo, "add", "docs.md")
        code, findings = self.preflight()
        self.assertEqual(code, 0, findings)

    def test_patch_lines_that_look_like_headers_are_parsed_as_content(self) -> None:
        (self.repo / "main.c").write_text("int main() {\n++ counter;\n-- counter;\n}\n", encoding="utf-8")
        git(self.repo, "add", "main.c")
        code, _ = self.preflight()
        self.assertEqual(code, 0)

    def test_base_mode_lints_commit_messages(self) -> None:
        (self.repo / "notes.md").write_text("Notes.\n", encoding="utf-8")
        git(self.repo, "add", "notes.md")
        git(self.repo, "commit", "-q", "-m", "Added notes")
        code, findings = self.preflight("--base", "main")
        self.assertEqual(code, 1)
        self.assertIn("commit-message", checks(findings))

    def test_flags_new_doc_link_to_missing_file(self) -> None:
        (self.repo / "guide.md").write_text("See [setup](docs/setup.md) and [readme](README.md).\n", encoding="utf-8")
        git(self.repo, "add", "guide.md")
        _, findings = self.preflight()
        self.assertEqual(
            [f["message"] for f in findings if f["check"] == "doc-broken-link"],
            ["Link to a file that doesn't exist: docs/setup.md"],
        )

    def test_flags_template_file_missing_its_dot(self) -> None:
        (self.repo / "gitignore").write_text("target/\n", encoding="utf-8")
        git(self.repo, "add", "gitignore")
        code, findings = self.preflight()
        self.assertEqual(code, 1)
        self.assertIn("template-dot-missing", checks(findings))

    def test_nothing_staged(self) -> None:
        completed = run_script("preflight.py", cwd=self.repo)
        self.assertEqual(completed.returncode, 0)
        self.assertIn("Nothing to check", completed.stdout)


class RepoAuditTest(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def audit(self, repo: Path) -> tuple[int, list[dict]]:
        completed = run_script("repo_audit.py", "--json", str(repo))
        return completed.returncode, json.loads(completed.stdout)["findings"]

    def test_flags_a_neglected_repository(self) -> None:
        repo = new_repo(self.root / "bad")
        (repo / "README.md").write_text("# Bad\n", encoding="utf-8")
        (repo / ".env").write_text(f"DB_PASSWORD={FAKE_PASSWORD}\n", encoding="utf-8")
        (repo / ".github" / "workflows").mkdir(parents=True)
        (repo / ".github" / "workflows" / "ci.yml").write_text(
            "on: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n"
            "      - uses: tj-actions/changed-files@v45\n"
            '      - run: echo "${{ github.event.issue.title }}"\n',
            encoding="utf-8",
        )
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "initial")
        code, findings = self.audit(repo)
        self.assertEqual(code, 1)
        expected = {
            "gitignore-missing",
            "tracked-forbidden",
            "tracked-secret",
            "workflow-permissions",
            "workflow-unpinned-action",
            "workflow-script-injection",
            "license-missing",
            "commit-messages",
        }
        self.assertTrue(expected <= checks(findings), expected - checks(findings))

    def test_repository_built_from_the_templates_is_clean(self) -> None:
        repo = self.root / "good"
        copy_template(repo)
        for path in repo.rglob("*"):
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                text = "\n".join(line for line in text.splitlines() if "TEMPLATE:" not in line) + "\n"
                text = re.sub(r"\{\{([A-Z0-9_]+)\}\}", lambda m: m.group(1).lower().replace("_", " "), text)
                path.write_text(text, encoding="utf-8")
        workflows = repo / ".github" / "workflows"
        (workflows / "ci-java-maven.yml").rename(workflows / "ci.yml")
        (workflows / "ci-python-uv.yml").unlink()
        (workflows / "ci-node.yml").unlink()
        (repo / "LICENSE").write_text("MIT License\n", encoding="utf-8")
        (repo / ".env.example").write_text("APP_PORT=8080\n", encoding="utf-8")
        readme = repo / "README.md"
        lines = readme.read_text(encoding="utf-8").splitlines()
        readme.write_text("\n".join(line for line in lines if "docs/images/" not in line) + "\n", encoding="utf-8")
        new_repo(repo)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "chore: initialize repository from the templates")
        code, findings = self.audit(repo)
        self.assertEqual(code, 0, findings)
        self.assertEqual([f for f in findings if f["severity"] != "info"], [])

    def test_python_tools_run_only_from_pre_commit_or_ci_count_as_configured(self) -> None:
        repo = new_repo(self.root / "py")
        (repo / "pyproject.toml").write_text('[project]\nname = "x"\nrequires-python = ">=3.12"\n', encoding="utf-8")
        (repo / "requirements.txt").write_text("requests>=2\n", encoding="utf-8")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "feat: start the project")
        python_checks = {"python-linter-missing", "python-typecheck-missing", "python-unlocked"}
        self.assertEqual(python_checks & checks(self.audit(repo)[1]), python_checks)

        (repo / ".pre-commit-config.yaml").write_text(
            "repos:\n  - repo: https://github.com/astral-sh/ruff-pre-commit\n", encoding="utf-8"
        )
        (repo / ".github" / "workflows").mkdir(parents=True)
        (repo / ".github" / "workflows" / "ci.yml").write_text("steps:\n  - run: uv run mypy src\n", encoding="utf-8")
        (repo / "requirements.txt").write_text("requests==2.32.5\n", encoding="utf-8")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "build: wire up ruff, mypy and pinned requirements")
        self.assertEqual(python_checks & checks(self.audit(repo)[1]), set())


if __name__ == "__main__":
    unittest.main()
