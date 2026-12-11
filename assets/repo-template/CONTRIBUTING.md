<!-- TEMPLATE: Replace every {{PLACEHOLDER}}, then delete every TEMPLATE comment. -->
# Contributing to {{PROJECT_NAME}}

Thank you for helping. This guide covers setup, how we work, and what a good contribution
looks like.

## Development setup

1. Install {{PREREQUISITES}}.
2. Clone the repository and copy `.env.example` to `.env`.
3. Install the git hooks: `pre-commit install`
4. Run all checks: `{{CHECK_COMMAND}}`

## Workflow

- For anything beyond a small fix, open or pick an issue first so we can agree on the approach.
- Branch from an up-to-date `main`, named `<type>/<issue>-<short-summary>`, for example
  `fix/57-null-tutor-email`.
- Keep each pull request to one logical change; split larger work into several PRs.
- Every change reaches `main` through a pull request with passing CI. Nobody pushes to `main`
  directly.

## Commit messages

We use [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):

```text
<type>(<optional scope>): <description>

<optional body: what changed and why>

<optional footers: Closes #123, BREAKING CHANGE: ...>
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`,
`revert`. Write the description in the imperative mood, lowercase, without a trailing period,
for example `fix(enrollment): reject enrollment when the session is full`. The `commit-msg`
hook checks this.

## Code style

- Formatting is automatic: `{{FORMAT_COMMAND}}`. Please don't hand-format.
- Linting and type checks must pass: `{{LINT_COMMAND}}`.
- Follow the patterns already in the codebase; consistency beats personal preference.

## Tests

- Behaviour changes need tests. Bug fixes need a regression test that fails without the fix.
- Never skip, delete or weaken a test to make the build pass.
- Run `{{TEST_COMMAND}}` before pushing.

## Pull requests

- Fill in the PR template and link the issue (`Closes #123`).
- The PR title must be a valid Conventional Commit header: we squash-merge, and the title becomes
  the commit message on `main`.
- Reply to every review comment; the reviewer resolves their own threads.

## AI-assisted contributions

AI tools are welcome. You are responsible for every line you submit: understand it, test it, and
confirm that the APIs and packages it uses really exist and are appropriate. Mention significant
AI assistance in the PR description. The same review standards apply to all code.

## Security

Please don't report vulnerabilities in public issues. See [SECURITY.md](SECURITY.md).
