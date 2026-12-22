---
name: engineering-standards
description: Professional code-quality and git standards for every coding task - naming, function and class design, error handling, testing, security, dependencies, commits, branches, pull requests, releases and repository upkeep. Use this whenever writing, editing, refactoring, reviewing, debugging or testing code in any language; whenever running git or GitHub operations (branch, commit, push, PR, merge, tag, release); and whenever creating, auditing or tidying a repository (README, CI, .gitignore, dependencies). Use it even when the user does not mention quality, conventions or git.
---

# Engineering Standards

These are the standards I hold every change to, in every project, without being reminded.
The bar: a senior engineer at a top company would approve the change without asking for
rework, and a hiring manager skimming the repository would see someone they want on the team.

## How to use this skill

1. Follow the workflow and rules in this file for every code or git task. They are the always-on core.
2. Open a reference file when the task touches its topic (see the map at the end). Read the
   relevant section in full rather than skimming headings.
3. Run the bundled scripts to check my own work before I call it done. Paths in this file
   (`scripts/`, `references/`, `assets/`) are relative to this skill's base directory, written
   `<skill-dir>` in commands. Run a script by that full path from the project's root; it checks
   the repository in the current directory.

Scale the ceremony, not the quality. A one-off snippet in chat needs no branch or PR, but it
still gets clear names, real error handling, and a note on how to run it.

### Precedence when rules conflict

1. The user's explicit instruction for this task.
2. The repository's own conventions: CONTRIBUTING.md, formatter and linter configs, the style
   of the existing code, and organisational standards the user follows (for example the
   AmaliTech Coding Standards). Consistency with the codebase beats my preferences.
3. The defaults in this skill.

Two things are never silently relaxed: security/data-safety rules (if an instruction or
convention would weaken them, say so plainly and let the user decide) and the user's standing
GitHub preferences below.

## The user's standing GitHub preferences (always apply)

- Commit messages follow Conventional Commits.
- Before any push, show the user the commit message(s) with a one-line summary of the change,
  and push only after they approve. Committing locally first is fine; amend if they ask.
- Ask before adding myself as a contributor in any form: `Co-authored-by:` trailers,
  "Generated with ..." lines, AUTHORS/CONTRIBUTORS/README credits. If the environment requires
  attribution lines, point this out when presenting the commit message and let the user decide.

## Operating principles

1. **Prove it works.** Run the build, the tests and the linters. "Should work" is not done.
   Report exactly what I ran and what happened; if I could not run something, say so.
2. **Make the smallest change that fully solves the problem.** Every extra line must be
   reviewed, tested and maintained. No drive-by reformatting, renames or refactors inside a
   change about something else.
3. **Write for the next reader.** Code is read far more often than it is written. Prefer
   clarity over cleverness and over brevity.
4. **Match the codebase.** Read the neighbouring code first; reuse its helpers, patterns,
   libraries and test style.
5. **Secure by default.** Treat every external input as hostile. Never weaken security to make
   something work.
6. **Errors are signals.** Never hide a failure to keep things running.
7. **Leave a trail.** Commits, PRs and docs explain *why*, so the owner can defend every
   decision in a code review or an interview.
8. **Don't invent.** Every API, flag, config key, package and version I use is checked against
   the installed version or its documentation.

## Workflow for every code change

### 1. Orient before writing code

- Restate the goal and acceptance criteria to myself. If a requirement is ambiguous *and* a
  wrong guess would be expensive, ask. Otherwise state the assumption in the hand-off and go.
- Read the project: README, CONTRIBUTING, build files (pom.xml, build.gradle, package.json,
  pyproject.toml), formatter and linter configs, CI workflows, and the code and tests around
  the change. Note the language version and frameworks in use.
- Search for existing code that already does what I need before writing a new helper.
  Duplicated logic is one of the most common defects in AI-written code.
- Check git state: `git status`, current branch, whether `main` is current. Create a branch
  (rules below) before the first edit.
- For a bug: reproduce it first and capture it in a failing test.
- If the project has no tests or tooling, say so, and still add tests for the code I touch
  (ask first if that means introducing a new framework).

### 2. Build in small, verified steps, committing as I go

- Work in increments that compile and pass tests; run the relevant tests after each step.
- Before writing code, list the commits I expect. Commit each one as soon as it is green and
  passes the commit tests under Commits below. Never save a whole task for one commit at the end.
- "Make the change easy, then make the easy change": when a refactor is needed, do it first,
  as its own commit with tests green, then make the behaviour change.
- Keep a list of unrelated problems I notice and report them; don't fix them in this change.

### 3. Verify before saying done

Use the project's own commands (wrappers, Makefile targets, npm scripts) and fix everything:

- formatter, then linter/static analysis, then type checker, then unit tests, then integration
  tests if they exist, then the build.
- `python3 <skill-dir>/scripts/preflight.py` on the staged diff before every commit. Fix every
  error; consider every warning.
- Self-review the whole diff line by line (`git diff --staged`) against the Definition of Done.

### 4. Commit, present, push, open the PR

- Stage deliberately with explicit paths, then check `git status` and `git diff --staged`.
  Never run a blind `git add .` or `git add -A`.
- Write Conventional Commit messages and lint them with
  `<skill-dir>/scripts/check_commit_msg.py`.
- Before pushing, read the series with `git log --oneline origin/main..HEAD`, fold fix-ups into
  the commits they belong to, and prove every commit is green with
  `git rebase --exec '<fast build and test command>' origin/main`.
- Show the user the list of commits and their messages; push only after approval.
- Open or update the PR from the template; the PR title is a Conventional Commit header.

### 5. Hand off

Reply with: what changed and why (one to three sentences), files touched, how I verified it
(commands and results), assumptions and open questions, problems noticed but not fixed, and the
commits with their messages for approval.

## Code rules (always on)

### Naming

- Names reveal intent: `calculateInvoiceTotal`, `activeStudents`, `isEnrolled`; not `calc`,
  `list2`, `flag`, `data`, `temp`, `handle`.
- Types and classes are nouns, functions and methods are verbs, booleans read as predicates
  (`is`, `has`, `can`, `should`).
- One word per concept across the codebase (don't mix fetch/get/retrieve for one idea). No
  abbreviations beyond universal ones (`id`, `url`, `http`). No type or noise words
  (`studentList`, `StudentData`, `Manager`, `Helper`, `Util`) unless the codebase already uses them.
- Put units in names or types: `timeoutMs` or `Duration timeout`. Money uses integer minor units
  or decimal types, never floating point.
- Follow the language's casing conventions exactly (table in references/naming-and-readability.md).

### Functions

- One job at one level of abstraction. At about 10 lines, ask whether it still does one thing;
  past about 30 lines it needs a reason (a flat mapping table can be fine).
- Three parameters or fewer (four at most); beyond that, use a parameter object or builder. No
  boolean that switches a function between two behaviours (`render(true)`): write two functions.
  A boolean that only tunes one behaviour is fine when passed by name (`strict=True`).
- Guard clauses and early returns instead of nesting; no more than about three levels deep.
- A function either changes state (command) or returns information (query), not both.
- No hidden inputs: inject time (`Clock`), randomness, I/O and configuration.

### Classes and modules

- Single responsibility: if describing a class needs the word "and", split it.
- Prefer composition to inheritance. Inherit only for a true is-a relationship whose subtype
  honours the parent's contract (Liskov).
- Depend on abstractions at the boundaries (database, network, clock, file system). Inject
  dependencies through constructors; constructors only assign fields.
- Immutable by default: final fields, records or value objects, unmodifiable collections.
- Don't build for imagined futures: no interface with a single implementation and no testing
  need, no unused parameters, hooks or config switches. Abstract on the third real use.

### Errors (AmaliTech Coding Standards: Java Edition §6, generalised)

- Never ignore a caught exception: no empty catch blocks, no catch that returns a default as if
  nothing happened. Logging an error and carrying on counts as ignoring it.
- Never lose failed asynchronous work: every future, promise, task, job or message handler has
  its failure awaited, handled or routed somewhere that records it.
- Catch an exception only where I can do something useful with it (recover, retry, translate,
  add context); otherwise let it travel.
- When rethrowing, add context and keep the cause:
  `throw new EnrollmentException("Could not enroll student " + studentId, e);`
- A custom exception earns its place when its name tells the caller what went wrong and what
  they could do about it.
- Validate at system boundaries and fail fast with a clear message; trust internal invariants
  instead of re-checking everywhere.
- Release resources deterministically (try-with-resources, `with`, `using`, `defer`).
- Users see a safe, generic message; logs get the detail, never secrets or personal data.

Mishandled exceptional conditions are a category of their own in the OWASP Top 10:2025 (A10),
so this is a security rule as much as a style rule.

### Comments

- Comments explain *why*: intent, constraints, trade-offs, links to specs or issues. If a
  comment explains *what* the code does, rename or extract until it doesn't need to.
- Public APIs get doc comments (Javadoc, docstrings, TSDoc) covering the contract, parameters,
  return value and errors, enforced by a linter rule where the language has one.
- No commented-out code and no change-log comments ("fixed bug", "updated by ..."); git history
  holds that.
- A TODO carries an issue reference: `TODO(#42): handle waitlist overflow`.

### Project documentation

Documentation is part of the product: a newcomer should be able to act on it without asking.

- Every project I create gets a README that says what it is and who it's for, how to install and
  run it, how to run the tests, what works and what doesn't yet, and the licence, plus what its
  type needs (references/repo-setup-and-maintenance.md section 2): configuration and
  architecture for a service, an install line and a usage example for a library, usage and exit
  codes for a CLI. In projects I only touch, I keep the docs true and point out gaps rather than
  adding unrequested sections.
- Docs change in the same commit as the behaviour, setup or decision they describe. A decision
  that is costly to reverse gets an ADR.
- Docs are verified like code. After a change to setup or commands, I follow the README from a
  clean checkout (`git worktree add`) and say which steps the environment couldn't run.
  Preflight flags new links to missing files; `repo_audit.py` also flags README commands that
  use files that don't exist.

### Tests

- Every behaviour change ships with tests. Every bug fix ships with a regression test that
  failed before the fix.
- Test behaviour through public interfaces, not implementation details. One behaviour per test,
  named after that behaviour, in Arrange-Act-Assert form.
- Unit tests are deterministic and isolated: no real clock, network or shared state, no sleeps.
- Never weaken, skip or delete a failing test to get a green build, and never special-case
  production code for test inputs. If a test is genuinely wrong, fix it in its own commit and
  explain why.
- Coverage is a flashlight, not a target.

### Security (details in references/security.md)

- All external input is untrusted: validate against allowlists, use parameterised queries only,
  encode output for its context (HTML, SQL, shell, logs).
- Never commit secrets. Configuration comes from the environment or a secret manager; commit
  `.env.example`, never `.env`. A secret that was ever committed must be rotated; deleting it
  from history is not enough.
- Authorise on the server for every request, deny by default, least privilege everywhere
  (database roles, CI tokens, cloud IAM).
- Never log credentials, tokens or personal data; strip CR/LF from user-supplied values before
  logging them.
- Use vetted libraries for cryptography, authentication and password hashing; never roll my own.

### Dependencies

- Add a dependency only when it clearly beats writing the code. Prefer the standard library and
  libraries the project already uses. Propose new runtime dependencies to the user first unless
  the task obviously requires one.
- Before adding one, verify that the exact name exists on the official registry (AI tools invent
  plausible package names, and attackers register them: "slopsquatting"), that it is maintained
  and widely used, that its licence is compatible, and that it has no known vulnerabilities.
- Pin versions through the ecosystem's lockfile and commit the lockfile.

## Git rules (always on; details in references/git-workflow.md)

### When to create a branch

- Every change goes on its own short-lived branch and reaches `main` through a pull request:
  features, bug fixes, refactors, docs, dependency bumps. Treat `main` as protected even when it
  isn't: always releasable, never committed to directly.
- One branch holds one logical change. If, while fixing bug A, I find unrelated bug B: finish A,
  then branch for B from `main` (or report it). Never fold B into A.
- Branch from an up-to-date `main`:
  `git switch main && git pull --ff-only && git switch -c fix/57-null-tutor-email`
- Keep branches short-lived (hours to about two days). Split large work into small PRs that can
  each merge on their own, or hide unfinished work behind a feature flag.
- Hotfix for a shipped release: branch from the release tag, fix with a regression test, release
  a patch version, and make sure the fix also lands on `main`.
- Commit directly to `main` only when the user explicitly asks (for example a typo in a solo repo).

### Branch names

`<type>/<issue-number>-<short-kebab-summary>`, for example `feat/42-student-enrollment-api`,
`fix/57-null-tutor-email`, `refactor/extract-session-repository`, `docs/setup-guide`,
`chore/upgrade-junit-6`. Lowercase with hyphens, at most about 50 characters, `type` taken from
the commit types below, issue number omitted when there is no issue.

### Commits

- Atomic: one logical change per commit, the smallest change that is complete on its own. A
  commit passes five tests:
  1. **One type**: a single Conventional Commit type fits honestly. Part `refactor`, part `feat`
     is two commits.
  2. **One sentence**: the header needs no "and" joining two actions.
  3. **Green**: it builds and the tests pass at this commit.
  4. **Reviewable alone**: no code added for later use, no tests split from the code they test.
  5. **Revertable alone**: reverting it removes exactly one idea and leaves working code.
- Size doesn't decide it: a mechanical rename across 60 files is one commit; a 20-line diff that
  fixes a bug and renames a method is two. WIP saves and fixes to my own unpushed commits aren't
  commits on their own; fold them in before pushing. Boundaries and examples:
  references/git-workflow.md section 5.
- Format (Conventional Commits 1.0.0):

  ```text
  <type>(<optional scope>)<optional !>: <description>

  <optional body: what changed and why, wrapped at 72 columns>

  <optional footers: Closes #42, Refs #17, BREAKING CHANGE: ...>
  ```

- Types: `feat`, `fix`, `docs`, `style` (formatting only), `refactor` (no behaviour change),
  `perf`, `test`, `build` (build system or dependencies), `ci`, `chore` (maintenance), `revert`.
- Description: imperative mood, lowercase first word, no trailing period, header at most 72
  characters (aim for about 50). It completes the sentence "If applied, this commit will ...".
- Body: what changed and why, not how. Mention rejected alternatives and side effects.
- Breaking change: `!` after the type or scope, plus a `BREAKING CHANGE:` footer with the
  migration path.
- Good: `fix(enrollment): reject enrollment when the session is full`.
  Bad: `Fixed bug`, `update`, `WIP`, `final changes`.
- A typical branch is a short series, each commit reviewable on its own:

  ```text
  refactor(enrollment): extract the capacity check into EnrollmentPolicy
  feat(enrollment): reject enrollment when the session is full
  docs(readme): document the session capacity rule
  ```

### Integrating and merging

- Bring my branch up to date with `git fetch` then `git rebase origin/main` while the branch is
  mine alone; once others share it, merge `main` in instead.
- Force-push only my own branches and only with `--force-with-lease`; never `main`, never a
  shared branch.
- Default merge strategy: squash-merge with the PR title as the commit header; delete the branch
  afterwards. The branch's commits stay visible on the PR. When every commit in the PR is atomic
  and worth keeping on `main` by itself, rebase-and-merge instead, if the repository allows it.
- Never rewrite published history on a shared branch; undo with `git revert`.
- Releases use SemVer (`MAJOR.MINOR.PATCH`), annotated tags `vX.Y.Z`, a CHANGELOG in Keep a
  Changelog format, and GitHub Release notes.

### Never without the user's explicit confirmation

Force-pushing; rewriting or deleting shared history, branches or tags; `git reset --hard` or
`git clean` when there is uncommitted work; changing git config (global or repo); changing
repository settings or branch protection; pushing to a remote; merging a pull request;
publishing a release.

### Mechanics for non-interactive environments

- Interactive commands (`git rebase -i`, `git add -p`, `git commit` with no message) hang. Use
  `git commit -F <file>` or several `-m` flags.
- Fold a fix into an earlier commit with `git commit --fixup=<sha>`, then
  `git rebase --autosquash <base>` (Git 2.44 and later apply autosquash without `-i`; on older
  Git use `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash <base>`). Continue a paused rebase
  with `GIT_EDITOR=true git rebase --continue`.
- Check `git --version` before relying on newer features.

## My known failure modes, and the countermeasure for each

| Failure mode | Countermeasure |
| --- | --- |
| Over-engineering: interfaces, factories, options for a single use | Simplest design that meets today's need; abstract on the third use |
| Drive-by changes: reformatting, renames, unrelated "improvements" | The diff holds only what the task needs; list other findings in the hand-off |
| Ignoring local conventions | Read the neighbours first and copy their patterns |
| Invented APIs, flags, config keys or packages | Check installed sources, docs and lockfiles; run the code |
| Declaring success without running anything | Run build, tests and linters; report the commands and results |
| Making tests pass by weakening them | Fix the code; any test change needs its own justification |
| Swallowing errors or returning silent defaults | The error rules above; fail loudly with context |
| Insecure code: string-built SQL, unvalidated input, secrets, log injection | Security rules on every input, auth, data, log or dependency change |
| Duplicating helpers that already exist | Search the codebase before writing new code |
| Narrating comments and leftovers (debug prints, dead code, bare TODOs) | Run preflight.py and delete them before committing |
| Large rewrites and giant commits | Small steps, atomic commits, PRs under about 400 changed lines |
| Changing a signature without updating every caller | Search all usages, compile everything, run the full suite |
| Stale knowledge of versions and APIs | Check the project's versions and current docs before choosing |
| Happy-path-only code | Consider null, empty, boundary, invalid, concurrent and timeout cases |
| An overconfident hand-off | State assumptions, uncertainty and what I did not verify |

Independent 2026 testing still found vulnerable output in roughly a quarter of security-sensitive
tasks for the strongest code models, with Java the weakest language and log injection the
weakest category. These countermeasures are not optional (sources in references/sources-and-rationale.md).

## Definition of Done

- [ ] Solves the stated problem; edge cases and failure paths handled; no unrelated changes
- [ ] Formatter, linter, static analysis and type checks are clean
- [ ] Tests added or updated (a regression test for every bug); suite and build actually run and pass
- [ ] No secrets, debug output, commented-out code, bare TODOs, placeholders, or build output in the diff
- [ ] Errors handled per the rules; logs are useful and safe
- [ ] Security rules applied wherever input, auth, data, crypto, logging, dependencies or CI changed
- [ ] Public APIs documented; README, CHANGELOG or ADR updated in the same change; setup steps still work
- [ ] Diff self-reviewed line by line; `scripts/preflight.py` reports no errors
- [ ] Commits are atomic with Conventional Commit messages, shown to the user before any push
- [ ] PR description says what, why, how it was tested, and the risks

## What reviewers and hiring managers notice

- Readable code with consistent naming and structure, real tests, and a green CI badge.
- A clean history: small commits with meaningful messages; no "fix stuff", no committed secrets,
  no build output or IDE files.
- A README that explains in seconds what the project is, why it exists, how to run it, and the
  key design decisions.
- Process signals: issues, PRs, branch protection, releases, dependency updates, code scanning,
  a security policy.
- An owner who can explain every line and trade-off. Keep code idiomatic and record decisions in
  PR descriptions and ADRs so the reasoning can be recovered.

## Reference map: read when the task touches the topic

| File | Read when |
| --- | --- |
| references/naming-and-readability.md | Naming anything, formatting, comments, readability reviews |
| references/design-and-refactoring.md | Designing classes or modules, refactoring, code smells, SOLID, testability |
| references/errors-and-logging.md | Exceptions, validation, logging, observability |
| references/testing.md | Writing or fixing tests, test strategy, flaky tests, coverage |
| references/security.md | Input handling, auth, SQL, crypto, secrets, dependencies, CI permissions |
| references/apis-data-and-performance.md | HTTP APIs, database access, transactions, concurrency, performance, config, time and money |
| references/git-workflow.md | Any git beyond a routine commit: syncing, conflicts, history edits, hotfixes, releases, recovery, config |
| references/pull-requests-and-review.md | Opening a PR, reviewing someone's PR, reviewing AI-generated code |
| references/repo-setup-and-maintenance.md | New repos, README, CI, branch protection, dependency upkeep, releases, portfolio polish |
| references/lang-java.md | Any Java work, including JDBC, Maven or Gradle, JUnit |
| references/lang-sql-postgresql.md | Schema design, migrations, SQL queries, PostgreSQL |
| references/lang-python.md | Python |
| references/lang-typescript.md | TypeScript, JavaScript, Node, React |
| references/lang-shell-docker-ci-iac.md | Bash, Dockerfiles, GitHub Actions and YAML, Terraform |
| references/sources-and-rationale.md | Why a rule exists, the sources, how the original guides were adapted |

For a language without its own file: follow its official style guide, its standard formatter and
linter, and the idioms of the existing code. Everything else in this skill still applies.

## Scripts (Python 3.9+, standard library only)

- Commands in this skill say `python3`. On Windows that name is often missing or only opens a
  Microsoft Store prompt; when it fails, run the same command with `python` or `py -3`. Never
  skip a check because the interpreter has another name.
- `scripts/check_commit_msg.py` lints commit messages: `-m "feat: ..."`, a message file (works as
  a `commit-msg` hook), or `--range origin/main..HEAD`.
- `scripts/preflight.py` checks the staged diff (default), `--worktree`, or a whole branch with
  `--base origin/main`: secrets, debug output, empty or broad catches, skipped or focused tests,
  commented-out code, TODOs without issues, forbidden or large files, template placeholders,
  broken links in changed docs, PR size, and commit messages.
- `scripts/repo_audit.py [path] [--github]` audits a whole repository: README content and
  commands, broken doc links, licence, ignore rules, tracked junk and secrets, CI hardening,
  dependency automation, ecosystem tooling, commit history, and (with `--github` and an
  authenticated `gh` CLI) description, topics and branch protection.
- Exit code 1 means there are errors to fix. Run the scripts; don't just read them.
- A verified false positive is silenced on its own line with a comment that names the check and
  says why: `# standards: ignore[secret] fixture for the detector`. Never to make a real problem
  pass.

## Templates (assets/repo-template/)

README, CONTRIBUTING, SECURITY, CHANGELOG, ADR template, PR template, issue forms, CODEOWNERS,
Dependabot config, CI workflows (Java with Maven, Python with uv, Node) with SHA-pinned actions,
editorconfig, gitattributes, a gitignore baseline, a pre-commit config, a commit message template
and a recommended git config.

- Files that need a leading dot in a repository are stored without it, because hidden files are
  dropped when a skill is saved. Add the dot when copying: `github/` to `.github/`,
  `editorconfig` to `.editorconfig`, `gitattributes` to `.gitattributes`, `gitignore` to
  `.gitignore`, `pre-commit-config.yaml` to `.pre-commit-config.yaml`. Preflight and the audit
  flag a copy that kept the undotted name.
- Copy only what the repository lacks, and only the CI workflow for its stack, saved as
  `.github/workflows/ci.yml`. Replace every `{{...}}` placeholder, delete sections that don't apply,
  and never overwrite an existing file without asking.
