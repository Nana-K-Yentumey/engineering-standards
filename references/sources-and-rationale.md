# Sources and rationale

Why the rules in this skill are what they are, how the original guides were adapted, and where
the facts come from. Read this when a rule seems arguable, or when updating the skill.

## Contents

1. How this skill was built
2. Critique of the input guides
3. Self-critique, and the evidence behind it
4. Key decisions
5. Sources
6. Keeping the skill current

---

## 1. How this skill was built

Starting points were two guides provided by the user:

- **"Review AI-generated code"** from GitHub's documentation: functional checks, context and
  intent, code quality, dependency scrutiny, AI-specific pitfalls, collaborative review,
  automation and workflow improvement, with example prompts for Copilot Chat.
- **A Code Quality Guide** combining SOLID examples, a code-smell catalogue using Refactoring.Guru's
  taxonomy with its Extract Method and Extract Class procedures, three lab rules summarising §6 of
  the AmaliTech Coding Standards: Java Edition, and the first page of Google's Guide to Writing
  Testable Code (2008).

These were checked and extended with research in December 2026 into current standards, security
data and tooling (section 5).

## 2. Critique of the input guides

### "Review AI-generated code"

Kept: the order of checks; the focus on deleted or skipped tests, invented packages, licences and
slopsquatting; the idea of documenting expectations for AI-generated code in CONTRIBUTING.md; and
self-reviewing agents that screen a draft before human review.

Changed:

- It addresses a human reviewing AI output and leans on Copilot features. Here it becomes a
  tool-agnostic protocol I apply to my own output before handing it over
  (references/pull-requests-and-review.md section 8), and its example prompts become questions I
  answer explicitly.
- It recommends GitHub Code Quality, which became a paid product on GitHub Team and Enterprise
  Cloud when it reached general availability in July 2026. Personal repositories on the free plan
  need free equivalents: CodeQL default setup on public repositories, plus the language linters
  and static analysers listed in the language files.
- It calls slopsquatting "theoretical". The underlying risk is measured: studies find that code
  models invent package names at a meaningful rate and repeat the same invented names, which is
  what makes registering them viable for attackers. Treat it as a real supply-chain risk.
- "Prefer code that is well-documented and includes clear comments" conflicts with the other
  guide's "Comments" smell. Resolved as: comments explain why, public APIs get doc comments,
  narration is deleted.

Added: everything it leaves out, including git workflow, commit and PR standards, error handling,
testing integrity, security rules, repository upkeep and portfolio presentation.

### Code Quality Guide

SOLID:

- **Single responsibility**: kept, with a warning against splitting into dozens of one-method
  classes.
- **Open/closed**: the `SuperCoolGuitarWithFlames extends Guitar` example shows inheritance, not
  open/closed design, and leads to an explosion of subclasses. Replaced with composition for data
  variation and a strategy (`FeePolicy`) for behaviour variation, applied once real variants exist.
  Open/closed is not a ban on editing code.
- **Liskov**: the `Car`/`ElectricCar` example is kept, with a concrete remedy: the abstraction
  leaked "engine", so fix the interface (`start()`), not the subclass. Also noted:
  `AssertionError` is for impossible states, never API misuse.
- **Interface segregation**: kept; warned against one-method interfaces with single
  implementations everywhere.
- **Dependency inversion**: kept; clarified that it governs the direction of dependencies across
  I/O boundaries and does not mean an interface for every class.

Code smells:

- "Any method longer than ten lines should make you start asking questions" is kept as exactly
  that: a trigger to ask, not a limit. Past about 30 lines a method needs a reason.
- "Switch statements": an exhaustive `switch` over a sealed hierarchy (Java 21+) is good modern
  design; the smell is the same type-code switch repeated in several places.
- "Data class": records and DTOs at boundaries are idiomatic; the smell is behaviour living away
  from its data.
- "Comments": split into valuable why-comments and compensating what-comments.
- "Speculative generality" was defined in a way that overlaps dead code; redefined as abstraction
  built for imagined future needs, and called out as the most common over-engineering pattern in
  AI-written code.
- "Message chains" and "Middle man": fluent APIs, facades and adapters at boundaries are
  legitimate.
- Refactoring procedures gained two preconditions: tests pin behaviour first, and refactoring
  never shares a commit with behaviour changes.

AmaliTech lab rules: kept as the user's organisational standard, generalised beyond Java, extended
with what "something useful" means in a catch block, and linked to OWASP's new A10:2025 category.
The principle "do not lose failed asynchronous work" gets explicit rules for futures, promises,
tasks and jobs.

Google testability flaws: all four still hold. Nuances added: pure static helpers and constants
are fine (static mutable state and hidden I/O are the problem); creating value objects in a
constructor is fine. Added the two most common modern sources of untestable code: hidden time and
randomness, and I/O inside decisions.

## 3. Self-critique, and the evidence behind it

The failure-mode table in SKILL.md lists habits I have to correct for as a coding agent:
over-engineering, drive-by changes, ignoring local conventions, invented APIs and packages,
declaring success without running anything, weakening tests, swallowing errors, insecure defaults,
duplicating helpers, narrating comments, giant changes, incomplete signature changes, stale
knowledge, happy-path code and overconfident hand-offs. External data supports the emphasis:

- **Security.** Veracode's 2025 GenAI Code Security Report found security flaws in 45% of tasks
  across more than 100 models, with Java the worst language. Its October 2026 update reported the
  average security pass rate rising to 62%, with Claude Opus 5.5 and GPT-6-Sol tied at the top on
  73%, while Java stayed the clear outlier at a 31% pass rate and log injection (CWE-117) was the
  weakest category at 13%. Even the best models fail about a quarter of these tasks, so Java,
  input handling and logging get deliberate checks.
- **Maintainability.** GitClear's analyses found that in 2024 copy-pasted lines exceeded moved
  (refactored) lines for the first time in its data, with duplicated blocks up sharply; its 2026
  "Maintainability Gap" report tracks continued growth in duplication, a collapse in refactoring,
  and error-masking as a risk signal. Hence "search before writing" and the error rules.
- **Supply chain.** The "We Have a Package for You!" study generated 576,000 code samples with 16
  models and found invented package names in every model, more often from open models than
  commercial ones, and often repeated. Hence the dependency verification steps.
- **CI supply chain.** The March 2025 compromise of `tj-actions/changed-files` rewrote version
  tags to run a secret-dumping payload across thousands of pipelines. Hence SHA pinning and
  workflow lockfiles.

## 4. Key decisions

| Decision | Reason | Alternative and when it fits |
| --- | --- | --- |
| Trunk-based development with short-lived branches and PRs | DORA links it to high delivery performance; simple; every change gated by CI | Git Flow, for products that ship and support several versions at once |
| Squash merge by default | One Conventional Commit per PR, linear history, easy revert, tolerant of WIP commits | Rebase merge for curated commit series; merge commits for long-running integration branches |
| Conventional Commits | The user's standing preference; machine-readable; drives SemVer and changelogs | Free-form 50/72 messages |
| Header at most 72 characters, lowercase description, no period | Readable in `git log --oneline` and on GitHub; consistent with commitlint's config-conventional rules (whose hard limit is 100) | |
| `SKILL.md` under 5,000 tokens, with preferences, guides and scripts before general rules | The Agent Skills specification recommends that size, and Claude Code keeps only the first 5,000 tokens of a skill after compaction. The body was about 6,050 tokens and is now about 3,050 (OpenAI's o200k tokenizer; Claude's count differs). General detail lives in the guides; a unit test guards the size | A longer body, if evals show that a removed rule is missed |
| Commit messages shown to the user before any push | The user's standing preference | |
| Ask before any AI attribution in commits or credits | The user's standing preference | |
| Actions pinned to commit SHAs, plus workflow lockfiles where available | Tags are mutable; OpenSSF Scorecard checks pinning; lockfiles (GA October 2026) also pin transitive actions | Version tags, only for actions you control |
| Java 25 LTS for new projects | Current LTS; JUnit 6 requires Java 17+ | Java 21 LTS where a course or organisation requires it |
| PostgreSQL tests via Testcontainers | Dialect fidelity | H2, which accepts and rejects different SQL |
| uv and Ruff for Python | Fast, integrated, widely adopted | Poetry, pip-tools, Black and Flake8 where a project already uses them |
| American spelling in identifiers | Matches the libraries and APIs around the code | Whatever the codebase already uses |
| Problem Details (RFC 9457) for API errors | Standard format; replaced RFC 7807 | Ad hoc error JSON |
| Singular table names by default | Mirrors entity names; avoids irregular plurals | Plural, when the schema already uses it |

## 5. Sources

Standards and guides:

- Conventional Commits 1.0.0: https://www.conventionalcommits.org/en/v1.0.0/
- commitlint rules reference: https://commitlint.js.org/reference/rules
- Semantic Versioning 2.0.0: https://semver.org/
- Keep a Changelog: https://keepachangelog.com/en/1.1.0/
- Google Engineering Practices (code review): https://google.github.io/eng-practices/
- Conventional Comments: https://conventionalcomments.org/
- DORA, trunk-based development: https://dora.dev/capabilities/trunk-based-development/
- Vincent Driessen, "A successful Git branching model" and its 2020 note of reflection:
  https://nvie.com/posts/a-successful-git-branching-model/
- Highlights from Git 2.44 (non-interactive autosquash):
  https://github.blog/open-source/git/highlights-from-git-2-44/
- Highlights from Git 2.54 (`git history`): https://github.blog/open-source/git/highlights-from-git-2-54/
- OWASP Top 10:2025: https://owasp.org/Top10/2025/
- OWASP Cheat Sheet Series: https://cheatsheetseries.owasp.org/
- OWASP Password Storage Cheat Sheet:
  https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP Application Security Verification Standard:
  https://owasp.org/www-project-application-security-verification-standard/
- RFC 9457, Problem Details for HTTP APIs: https://www.rfc-editor.org/rfc/rfc9457
- Michael Nygard, "Documenting Architecture Decisions":
  https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
- Refactoring.Guru, code smells: https://refactoring.guru/refactoring/smells
- Google Testing Blog, "Guide to Writing Testable Code":
  https://testing.googleblog.com/2008/11/guide-to-writing-testable-code.html
- github/gitignore templates: https://github.com/github/gitignore
- NIST SP 800-63B, Digital Identity Guidelines (authentication)

Skill authoring (checked December 2026):

- Agent Skills specification: https://agentskills.io/specification
- Anthropic, skill authoring best practices:
  https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
- Claude Code skills, including what survives compaction: https://code.claude.com/docs/en/skills

GitHub platform:

- About rulesets: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets
- Push protection for users:
  https://docs.github.com/en/code-security/how-tos/secure-your-secrets/prevent-future-leaks/push-protection-for-users
- Workflow dependency lockfiles: https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles
- Workflow lockfiles generally available (October 2026):
  https://github.blog/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available
- GitHub Code Quality generally available (July 2026):
  https://github.blog/changelog/2026-07-20-github-code-quality-is-now-generally-available
- Using your GitHub profile to enhance your resume:
  https://docs.github.com/en/account-and-profile/tutorials/using-your-github-profile-to-enhance-your-resume
- OpenSSF Scorecard checks: https://github.com/ossf/scorecard/blob/main/docs/checks.md

Research and incidents:

- Veracode, 2025 GenAI Code Security Report (press release):
  https://www.veracode.com/press-release/ai-generated-code-poses-major-security-risks-in-nearly-half-of-all-development-tasks-veracode-research-reveals/
- Veracode, October 2026 update on AI code security: https://www.veracode.com/?p=33104
- GitClear, "The Maintainability Gap: AI Code Quality in 2026":
  https://gitclear.com/the_ai_code_quality_maintainability_gap
- Spracklen et al., "We Have a Package for You! A Comprehensive Analysis of Package Hallucinations
  by Code Generating LLMs": https://arxiv.org/abs/2406.10279
- Semgrep, "Popular GitHub Action tj-actions/changed-files is compromised":
  https://semgrep.dev/blog/2025/popular-github-action-tj-actionschanged-files-is-compromised

Versions:

- Oracle Java SE Support Roadmap: https://www.oracle.com/java/technologies/java-se-support-roadmap.html
- JUnit 6.0.0 release notes: https://docs.junit.org/6.0.0/release-notes/
- Python 3.15.0 release: https://www.python.org/downloads/release/python-3150/

## 6. Keeping the skill current

- Facts and versions here are current as of December 2026. Review them quarterly: language LTS
  releases, OWASP updates, GitHub features, tool versions.
- The action SHAs and hook versions in `assets/repo-template/` are a December 2026 snapshot.
  In a real repository Dependabot keeps them current; refresh the templates when updating the skill.
- Keep every file name in the skill visible: saved skills drop hidden files and folders, which is
  why the template stores `github/`, `gitignore` and the like without their dot. A unit test
  enforces this.
- When the user corrects my behaviour, update the rule that should have prevented the mistake.
- Changes to this skill follow its own standards: small, explained, and verified.
