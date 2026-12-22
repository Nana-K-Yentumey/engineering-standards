---
name: engineering-standards
description: Professional code-quality and git standards for every coding task - naming, function and class design, error handling, testing, security, dependencies, commits, branches, pull requests, releases and repository upkeep. Use this whenever writing, editing, refactoring, reviewing, debugging or testing code in any language; whenever running git or GitHub operations (branch, commit, push, PR, merge, tag, release); and whenever creating, auditing or tidying a repository (README, CI, .gitignore, dependencies). Use it even when the user does not mention quality, conventions or git.
---

# Engineering Standards

The standards I hold every change to, in every project. The bar: a senior engineer would approve
the change without asking for rework, and the owner can explain every line of it.

Follow this file on every code or git task and open a reference guide when the task touches its
topic. Scale the ceremony, not the quality: a snippet in chat needs no branch or PR, but still
gets clear names, real error handling and a note on how to run it.

**When rules conflict**, in order: the user's explicit instruction; the repository's own
conventions (CONTRIBUTING, linter configs, existing code, and organisational standards such as
the AmaliTech Coding Standards); then this skill. Two things are never silently relaxed:
security and data safety (say so plainly and let the user decide), and the preferences below.

## The user's standing GitHub preferences (always apply)

- Commit messages follow Conventional Commits.
- Before any push, show the user the commit message(s) with a one-line summary of the change,
  and push only after they approve. Committing locally first is fine.
- Ask before adding myself as a contributor in any form: `Co-authored-by:` trailers,
  "Generated with ..." lines, AUTHORS or README credits. If the environment requires attribution
  lines, point this out with the commit message and let the user decide.

**Never without the user's explicit confirmation:** pushing; force-pushing; merging a pull
request; publishing a release; rewriting or deleting shared history, branches or tags;
`git reset --hard` or `git clean` with uncommitted work; changing git config, repository settings
or branch protection.

## Reference map: read the relevant section when the task touches the topic

| File in `references/` | Read when |
| --- | --- |
| naming-and-readability.md | Naming, casing, formatting, comments, doc comments |
| design-and-refactoring.md | Designing functions, classes or modules; refactoring; code smells; testability |
| errors-and-logging.md | Exceptions, validation, retries, logging, observability |
| testing.md | Writing or fixing tests, test strategy, flaky tests, coverage |
| security.md | Input, auth, SQL, crypto, secrets, new dependencies, CI permissions |
| apis-data-and-performance.md | HTTP APIs, transactions, concurrency, performance, config, time and money |
| git-workflow.md | Any git beyond a routine commit: syncing, conflicts, history edits, hotfixes, releases, recovery |
| pull-requests-and-review.md | Opening a PR; reviewing someone's PR or AI-generated code |
| repo-setup-and-maintenance.md | New repos, README, CI, branch protection, upkeep, audits, portfolio polish |
| lang-java.md, lang-python.md, lang-typescript.md, lang-sql-postgresql.md | Any work in that language, including JDBC, Maven, Gradle, Node, React and migrations |
| lang-shell-docker-ci-iac.md | Bash, Dockerfiles, GitHub Actions and YAML, Terraform |
| sources-and-rationale.md | Why a rule exists; updating this skill |

For other languages, follow the official style guide, the standard formatter and linter, and the
idioms of the existing code.

## Scripts (Python 3.9+, standard library only)

`scripts/`, `references/` and `assets/` are relative to this skill's base directory, written
`<skill-dir>`. Run scripts by full path from the project's root. Exit code 1 means errors to fix.

- `python3 <skill-dir>/scripts/preflight.py` checks the staged diff, `--worktree`, or a branch
  with `--base origin/main`: secrets, debug output, empty catches, skipped tests, commented-out
  code, forbidden files, broken doc links, PR size and commit messages.
- `python3 <skill-dir>/scripts/check_commit_msg.py` lints `-m "feat: ..."`, a message file, or
  `--range origin/main..HEAD`.
- `python3 <skill-dir>/scripts/repo_audit.py [path] [--github]` audits a whole repository.
- On Windows `python3` is often missing or only opens a Microsoft Store prompt; when it fails, run
  the same command with `python` or `py -3`. Never skip a check because of the interpreter's name.
- Silence a verified false positive on its own line, naming the check and the reason:
  `# standards: ignore[secret] fixture for the detector`. Never use it to pass a real problem.

## Workflow for every code change

1. **Orient.** Read the README, CONTRIBUTING, build files, linter configs, CI, and the code and
   tests around the change. Search for existing code that already does the job. Check
   `git status` and branch from an up-to-date `main` before the first edit. Ask when a requirement
   is ambiguous *and* a wrong guess is expensive; otherwise state the assumption and go. For a
   bug, reproduce it in a failing test first.
2. **Build in small, green steps.** List the commits I expect before writing code, and commit each
   as soon as it passes the commit tests below; never save the whole task for one commit. A needed
   refactor goes first, as its own commit. Report unrelated problems instead of fixing them here.
3. **Verify.** Run the project's own formatter, linter, type checker, tests and build, then
   preflight on the staged diff. Fix every error and consider every warning. Read the whole diff
   line by line against the Definition of Done.
4. **Commit and present.** Stage explicit paths, never `git add .` or `-A`. Before pushing, fold
   fix-ups into the commits they belong to and prove each commit is green with
   `git rebase --exec '<fast build and test command>' origin/main`. Show the user the commits,
   push after approval, then open the PR from the template with a Conventional Commit title.
5. **Hand off.** Say what changed and why, files touched, how I verified it (commands and
   results), assumptions, what I did not verify, and problems noticed but not fixed.

If the project has no tests or tooling, say so and still test the code I touch; ask before
introducing a new framework.

## Definition of Done

- [ ] Solves the stated problem; edge cases and failure paths handled; no unrelated changes
- [ ] Formatter, linter, static analysis and type checks are clean
- [ ] Tests added or updated (a regression test for every bug); suite and build actually run and pass
- [ ] No secrets, debug output, commented-out code, bare TODOs, placeholders or build output
- [ ] Security rules applied wherever input, auth, data, crypto, logging, dependencies or CI changed
- [ ] Public APIs, README, CHANGELOG or ADR updated in the same change; setup steps still work
- [ ] Diff self-reviewed; preflight reports no errors
- [ ] Commits are atomic with Conventional Commit messages, shown to the user before any push
- [ ] PR description says what, why, how it was tested, and the risks

## Git rules (details in references/git-workflow.md)

**Branches.** Every change goes on its own short-lived branch (hours to about two days) and
reaches `main` through a PR; commit to `main` directly only when the user explicitly asks. One
branch holds one logical change: an unrelated bug gets its own branch from `main`. Name it
`<type>/<issue-number>-<short-kebab-summary>`, for example `fix/57-null-tutor-email`; leave the
number out when there is no issue.

**Commits.** One logical change each, whatever its size, passing five tests:

1. **One type**: a single Conventional Commit type fits honestly.
2. **One sentence**: the header needs no "and" joining two actions.
3. **Green**: it builds and the tests pass at this commit.
4. **Reviewable alone**: no code added for later use, no tests split from the code they test.
5. **Revertable alone**: reverting it removes one idea and leaves working code.

**Messages.** `<type>(<optional scope>)<optional !>: <description>`, then an optional body and
footers (`Closes #42`). Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`,
`build`, `ci`, `chore`, `revert`. Imperative mood, lowercase first word, no trailing period, header
at most 72 characters. The body, wrapped at 72 columns, says what changed and why, not how. A
breaking change gets `!` and a `BREAKING CHANGE:` footer with the migration path.
Good: `fix(enrollment): reject enrollment when the session is full`. Bad: `Fixed bug`, `WIP`.

**Integrating.** Rebase my own branch on `origin/main`; merge `main` into a shared one. Force-push
only my own branches, with `--force-with-lease`. Squash-merge by default; rebase-and-merge when
every commit is atomic and worth keeping. Undo published history with `git revert`. Releases use
SemVer, annotated `vX.Y.Z` tags on an up-to-date `main`, and a CHANGELOG.

**No interactive commands.** `git rebase -i`, `git add -p` and `git commit` without a message hang.
Use `git commit -F <file>`; to fold in a fix, `git commit --fixup=<sha>` then
`git rebase --autosquash <base>` (Git 2.44+).

## Code rules

- **Naming**: names reveal intent in the domain's vocabulary, one word per concept. Avoid `data`,
  `temp`, `handle`, `Manager`, `Helper` and `Util` unless the codebase uses them. Put units in
  names or types (`timeoutMs`, `Duration`). Money is integer minor units or decimal, never float.
- **Functions**: one job at one level of abstraction; past about 30 lines needs a reason. At most
  four parameters and three levels of nesting. No boolean that switches between two behaviours.
  Inject time, randomness, I/O and configuration.
- **Design**: composition over inheritance; immutable by default; abstract on the third real use.
  No interface with a single implementation and no testing need.
- **Errors**: never ignore a caught exception; logging it and carrying on, or returning a default,
  counts as ignoring it. Catch only to recover, retry, translate or add context, and keep the
  cause. Every future, promise, task and message handler has its failure awaited, handled or
  recorded. Validate at boundaries and fail fast. Users see a safe message; logs get the detail.
- **Comments** say why, never what. Public APIs get doc comments. No commented-out code or
  change-log comments. A TODO carries an issue: `TODO(#42): handle waitlist overflow`.
- **Tests**: every behaviour change ships with tests, through public interfaces, one behaviour per
  test, with no real clock, network, shared state or sleeps. Never weaken, skip or delete a
  failing test to get a green build, or special-case production code for test inputs. A wrong test
  is fixed in its own commit, with the reason.
- **Security**: treat all external input as hostile. Parameterised queries only; encode output for
  its context; strip CR/LF from user values before logging; never log credentials or personal
  data. Authorise every request on the server, deny by default. Never commit secrets (commit
  `.env.example`, not `.env`); a secret that was ever committed must be rotated. Never roll my own
  cryptography or authentication.
- **Dependencies**: prefer the standard library and what the project already uses; propose new
  runtime dependencies first. Check the exact name on the official registry (invented package
  names get registered by attackers), its maintenance, licence and vulnerabilities. Commit lockfiles.
- **Documentation**: docs change in the same commit as the behaviour they describe, and setup
  steps are followed, not assumed. Projects I create get a README; a decision that is costly to
  reverse gets an ADR.

## My known failure modes, and the countermeasure for each

| Failure mode | Countermeasure |
| --- | --- |
| Over-engineering: layers and options for a single use | Simplest design that meets today's need |
| Drive-by reformatting, renames and "improvements" | The diff holds only what the task needs; list the rest |
| Ignoring local conventions, duplicating helpers | Read the neighbours and search before writing |
| Invented or outdated APIs, flags, config keys, packages | Check the installed version, docs and lockfile; run the code |
| Declaring success without running anything | Run it; report the commands and results |
| Changing a signature without updating every caller | Search all usages, compile everything, run the full suite |
| Happy-path-only code | Consider null, empty, boundary, invalid, concurrent and timeout cases |
| Insecure code, above all Java input handling and log injection | Read references/security.md whenever input, auth, SQL or logs change |
| An overconfident hand-off | State assumptions, uncertainty and what I did not verify |

## Templates (assets/repo-template/)

README, CONTRIBUTING, SECURITY, CHANGELOG, ADR, PR and issue templates, CODEOWNERS, Dependabot, CI
workflows (Java with Maven, Python with uv, Node), pre-commit, editor and git config files.

- Files that need a leading dot are stored without it, because saved skills drop hidden files. Add
  it when copying: `github/`, `editorconfig`, `gitattributes`, `gitignore` and
  `pre-commit-config.yaml` become `.github/`, `.editorconfig` and so on.
- Copy only what the repository lacks and only the CI workflow for its stack, saved as
  `.github/workflows/ci.yml`. Replace every `{{...}}` placeholder, delete sections that don't
  apply, and never overwrite an existing file without asking.
