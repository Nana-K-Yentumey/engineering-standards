# engineering-standards

A Claude skill that holds coding and git work to one professional standard, from how a function
is named to when a fix gets its own branch, so the standard doesn't have to be restated in every
conversation.

[![CI](https://github.com/Nana-K-Yentumey/engineering-standards/actions/workflows/ci.yml/badge.svg)](https://github.com/Nana-K-Yentumey/engineering-standards/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

## What it does

With the skill loaded, Claude:

- applies one set of rules to naming, function and class design, error handling, testing,
  security and dependencies;
- works on short-lived branches in small Conventional Commits, each passing five tests (one type,
  one sentence, green, reviewable alone, revertable alone), and shows the commits for approval
  before anything is pushed;
- checks its own work with the bundled scripts before calling it done;
- sets up and maintains repositories (README, CI, Dependabot, branch protection) the same way
  every time.

Java, PostgreSQL and JDBC get the most depth, followed by Python, TypeScript, shell, Docker,
GitHub Actions and Terraform.

## What's inside

| Path | Contents |
| --- | --- |
| [`SKILL.md`](SKILL.md) | The rules that always apply: precedence, workflow, code and git standards, known failure modes, Definition of Done |
| [`references/`](references) | Fifteen topic guides, read only when a task needs them |
| [`assets/repo-template/`](assets/repo-template) | Starter files for new repositories, stored without leading dots |
| [`scripts/`](scripts) | Standard-library Python 3.9+ checks, with tests |
| [`evals/`](evals) | Tasks that measure what the skill changes in Claude's work (not in the `.skill` package) |

## Install

The repository root is the skill folder, so either package it or clone it.

For the Claude apps, download `engineering-standards.skill` from the
[latest release](https://github.com/Nana-K-Yentumey/engineering-standards/releases/latest) and
upload it as a custom skill. To build the package yourself instead:

```bash
git clone https://github.com/Nana-K-Yentumey/engineering-standards.git
cd engineering-standards
git archive --format=zip --prefix=engineering-standards/ -o engineering-standards.skill HEAD
```

For Claude Code, clone it into your personal skills folder:

```bash
git clone https://github.com/Nana-K-Yentumey/engineering-standards.git ~/.claude/skills/engineering-standards
```

## Using the scripts on any repository

The scripts work without the skill too. Run them from the repository you want to check:

```bash
python3 scripts/check_commit_msg.py -m "feat(api): add student search"
python3 scripts/preflight.py                  # the staged diff; --worktree or --base origin/main
python3 scripts/repo_audit.py path/to/repo    # add --github with an authenticated gh CLI
```

On Windows, use `python` or `py -3` if `python3` isn't found.

Exit codes: `0` when there are no errors, `1` when there are (or warnings, with `--strict`),
`2` when the script couldn't run, for example outside a git repository. `--json` prints findings
for other tools.

## Running the tests

```bash
python3 -m unittest discover -s scripts/tests -v
uvx ruff@0.17.7 check scripts && uvx ruff@0.17.7 format --check scripts
```

CI runs Ruff, and the tests on Python 3.9 and 3.13, for every push and pull request.

## Releasing

Pushing a SemVer tag runs CI, then builds `engineering-standards.skill` with the `git archive`
command above and attaches it, with a SHA-256 checksum, to a GitHub Release with generated notes.
A tag with a suffix, such as `v1.1.0-rc.1`, becomes a pre-release.

```bash
git switch main && git pull --ff-only
git tag -a v1.0.0 -m "v1.0.0"
git push origin v1.0.0
```

Download counts for each release asset:

```bash
gh api repos/Nana-K-Yentumey/engineering-standards/releases \
  --jq '.[] | .tag_name as $t | .assets[] | "\($t)  \(.name)  \(.download_count)"'
```

## How it works

`SKILL.md` stays short enough to load on every coding task. It points to a reference guide only
when the task touches that topic, so detail costs nothing until it's needed. Rules that can be
checked mechanically live in the scripts rather than in prose, and the scripts are tested.

```mermaid
flowchart LR
    task[Coding or git task] --> core[SKILL.md rules]
    core -->|topic needs detail| refs[references/]
    core --> work[Small, green commits]
    work --> checks[scripts: preflight, commit lint, audit]
    checks --> review[Commits shown for approval]
    review --> push[Push and pull request]
```

Why each rule exists, how the two original guides were adapted, and every source are in
[references/sources-and-rationale.md](references/sources-and-rationale.md).

## Status and limitations

- The scripts match patterns. They catch common mistakes quickly but complement, not replace, a
  language's real linters and GitHub code scanning.
- Versions, action SHAs and security data are current as of December 2026 and need a quarterly
  review; Dependabot keeps this repository's own CI actions up to date.

## License

[MIT](LICENSE) © 2026 Nana Yentumey
