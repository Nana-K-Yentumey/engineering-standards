# Git workflow

Git history is a product too. A reviewer, a future maintainer and a hiring manager all read it.
The goal is a `main` branch that is always releasable and a history where every commit is a
small, explained, working step.

## Contents

1. The model
2. Before starting work
3. When to create a branch
4. Branch names
5. What goes into one commit
6. Commit messages
7. Keeping a branch up to date
8. Resolving conflicts
9. Cleaning up history before review
10. Pushing
11. Merging
12. Hotfixes
13. Releases and tags
14. Undo and recovery
15. Repository hygiene
16. Recommended git configuration
17. Signing commits
18. Mechanics for non-interactive environments
19. Command quick reference

---

## 1. The model

Use trunk-based development with short-lived branches and pull requests (often called GitHub
Flow):

- `main` is always releasable and protected.
- Every change happens on a short-lived branch, goes through a PR with CI (and review in teams),
  and is squash-merged.
- Releases are tags on `main`.

Why: DORA's research associates high delivery performance with trunk-based development, and
describes it concretely as three or fewer active branches, merging into trunk at least daily,
and no code freezes. Short-lived branches conflict less and get feedback sooner.

Git Flow (permanent `develop`, `release/*`, `hotfix/*` branches) is designed for software that
ships explicit versions and supports several of them at once, such as libraries or installed
apps. Its author has since recommended a simpler flow for continuously delivered software. If a
project really must maintain several release lines, add `release/x.y` maintenance branches to the
model above rather than adopting all of Git Flow.

If the team already has a workflow, follow it.

## 2. Before starting work

```bash
git status                         # clean tree? which branch?
git switch main
git pull --ff-only                 # fails loudly instead of creating a surprise merge
git switch -c feat/42-student-enrollment-api
git --no-pager log --oneline -15   # learn the repo's commit style
```

- If the working tree holds unrelated uncommitted changes, don't mix them in. Ask the user, or
  stash them with a message (`git stash push -m "wip: unrelated header tweak"`).
- Read CONTRIBUTING.md for repo-specific rules (branch names, PR process, sign-off).

## 3. When to create a branch

| Situation | What to do |
| --- | --- |
| New feature | `feat/` branch from `main`; split into small PRs that each make sense alone |
| Bug fix | `fix/` branch from `main`; failing test first |
| Found an unrelated bug while on another branch | Don't fix it on the current branch. Note it, finish the current work, then branch `fix/` from `main`. If it blocks the current task, fix it on its own branch from `main`, merge that first, then rebase the current branch |
| A refactor is needed before a feature | A separate `refactor/` PR first; or, if small, a separate `refactor:` commit at the start of the feature PR |
| Documentation only | `docs/` branch |
| Dependency or build change | `build/` or `chore/` branch (Dependabot creates its own) |
| CI configuration | `ci/` branch |
| Hotfix for a shipped release | See section 12 |
| Experiment or spike | `spike/` branch that never merges; carry the findings into a real branch |
| Work that will take more than a couple of days | Stack small branches, or merge in small steps behind a feature flag; never a weeks-long branch |
| Typo in a README of a solo repo | Branch and PR by default; commit directly to `main` only if the user asks |
| A teammate's branch | Coordinate first; never rebase or force-push someone else's branch; push commits or open a PR against it |

**Stacked branches.** For a feature split into parts, branch `part-2` from `part-1`. When `part-1`
is squash-merged, `part-2` still contains `part-1`'s original commits; replay only its own commits
with `git rebase --onto origin/main part-1 part-2`. With `rebase.updateRefs` (Git 2.38+), rebasing
the top of a stack also moves the branches inside it.

## 4. Branch names

`<type>/<issue-number>-<short-kebab-summary>`

- `type` is one of the commit types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`,
  `build`, `ci`, `chore`, `revert` (plus `spike` and `release` if used).
- Lowercase letters, digits and hyphens, one slash, about 50 characters at most.
- Describe the change, not the person (`nana/stuff` tells nobody anything), unless the
  organisation's convention is `<username>/<summary>`.
- Examples: `feat/42-student-enrollment-api`, `fix/57-null-tutor-email`,
  `refactor/extract-session-repository`, `docs/setup-guide`, `ci/add-codeql`,
  `chore/upgrade-junit-6`.

## 5. What goes into one commit

A commit is one logical change: the smallest change that is complete on its own. Size doesn't
decide it. Five tests do, and every commit must pass all of them:

1. **One type.** A single Conventional Commit type describes it honestly. Part `refactor` and
   part `feat` is two commits.
2. **One sentence.** The header describes it without "and" joining two actions:
   `add csv import and fix date parsing` is two commits. `check_commit_msg.py` warns about this.
3. **Green.** It compiles and the tests pass at this commit, so `git bisect` and `git revert`
   work cleanly.
4. **Reviewable alone.** A reviewer can judge it without reading the next commit: no code added
   for later use, no tests separated from the code they test.
5. **Revertable alone.** Reverting it leaves working code and removes exactly one idea.

So a mechanical rename across 60 files is one commit (one type, one sentence, and quick to review
because it is mechanical), while a 20-line diff that fixes a bug and renames a method is two.

**Usual boundaries**, each its own commit:

| Change | Type |
| --- | --- |
| Preparatory refactor (rename, extract, move) with no behaviour change | `refactor` |
| Behaviour change together with the tests that prove it | `feat` or `fix` |
| Formatter run or whitespace clean-up | `style` |
| Dependency upgrade with only the code changes it forces | `build` |
| Tests added for existing, untested code | `test` |
| Documentation that stands on its own (a README section, a guide) | `docs` |
| CI, build or tooling configuration | `ci`, `build` or `chore` |

**Keep together**, because splitting would fail test 3 or 4: a test and the code it tests; a
migration and the code that needs it (unless doing expand-and-contract for a zero-downtime
deploy, where each phase is its own commit); a signature change and all its callers; doc
comments and the code they document.

**Not commits on their own**: WIP save points, fixes to my own unpushed commits ("fix typo",
"fix tests", "address lint"), one commit per file touched, and reverts of unpushed work. Fold
them into the commit they belong to before pushing (section 9).

**Example**, for "reject enrollment when a session is full":

```text
refactor(enrollment): extract the capacity check into EnrollmentPolicy
feat(enrollment): reject enrollment when the session is full
docs(readme): document the session capacity rule
```

The same work split badly:

```text
feat: add EnrollmentPolicy class    # unused until the next commit: not reviewable alone
feat: use EnrollmentPolicy          # refactor and behaviour change mixed: two types
test: add enrollment tests          # tests split from the code they test
fix: fix failing test               # shows an earlier commit was not green
```

**Working this way:**

- Before writing code, list the commits I expect, in order. The list will change as I learn;
  that's fine.
- Make the changes in that order and commit each before starting the next. Untangling a mixed
  working tree afterwards is error-prone, and `git add -p` is interactive, so it hangs here.
- Before pushing a series, prove every commit is green:
  `git rebase --exec '<fast build and test command>' origin/main` (for example
  `./mvnw -q verify`, `uv run pytest -q` or `npm test`). It runs the command after each commit,
  stops at the first failure, and rewrites nothing when the branch is already up to date.
- A pull request is one shippable change made of one or more such commits. With squash merging
  it lands on `main` as a single commit; its individual commits stay visible on the PR.

**Also:**

- **Generated files**: commit lockfiles; never commit build output; commit generated sources only
  when the build cannot regenerate them, and mark them `linguist-generated` in `.gitattributes`.
- **Never commit** secrets, `.env`, build output, dependency folders, IDE or OS files, large
  binaries, commented-out code, debug prints or conflict markers.
- Before every commit: `git diff --staged`, then `python3 <skill-dir>/scripts/preflight.py`.

## 6. Commit messages

Conventional Commits 1.0.0:

```text
<type>(<scope>)<!>: <description>

<body>

<footers>
```

**Choosing the type**

| Type | Use for |
| --- | --- |
| `feat` | A new or changed capability users or API clients can see |
| `fix` | Corrects wrong behaviour |
| `perf` | Faster or leaner, same behaviour |
| `refactor` | Restructures code without changing behaviour or fixing a bug |
| `style` | Formatting, whitespace, import order: no change in meaning (not CSS work, which is `feat` or `fix`) |
| `test` | Adds or corrects tests only |
| `docs` | Documentation only (README, doc comments, ADRs) |
| `build` | Build system, dependencies, packaging, Dockerfiles |
| `ci` | CI configuration and scripts |
| `chore` | Other maintenance that touches neither source nor tests (`.gitignore`, editor config) |
| `revert` | Reverts an earlier commit |

**Scope**: an optional noun for the area touched (`enrollment`, `auth`, `db`, `api`, `deps`). Keep
the set stable within a repository; leave it out for cross-cutting changes.

**Description**

- Imperative mood, completing "If applied, this commit will ...": `add`, `fix`, `remove`, not
  `added`, `fixes`, `adding`.
- Lowercase first word, no trailing period.
- Header (type, scope and description together) at most 72 characters, ideally about 50.
- Specific: say what changed where. `fix(auth): reject expired refresh tokens`, not `fix: bug`.

**Body** (optional but expected for anything non-trivial): wrap at 72 columns; explain what
changed and why, the context, the alternatives rejected and any side effects. Bullet lists are
fine. The diff already shows how.

**Footers** use git-trailer format: `Closes #42` (GitHub closes the issue when this reaches the
default branch), `Refs #17`, `BREAKING CHANGE: <what breaks and how to migrate>`,
`Reviewed-by: Name <email>`. Add `Co-authored-by:` for human collaborators; add AI attribution
only with the user's approval.

**Breaking changes**: put `!` before the colon and add a `BREAKING CHANGE:` footer with the
migration path. Any type can be breaking.

**Examples**

```text
feat(enrollment): reject enrollment when the session is full

Enrolling past capacity let two tutors double-book a room. The insert now
runs as a conditional update on the session row, so concurrent requests
cannot both pass the capacity check.

Closes #57
```

```text
refactor(db): extract StudentRowMapper from JdbcStudentRepository
```

```text
feat(api)!: return enrollment dates as ISO 8601 strings

BREAKING CHANGE: `enrolledAt` was epoch milliseconds and is now an ISO 8601
string in UTC (for example 2026-03-01T09:00:00Z). Clients must parse the
new format.
```

```text
revert: feat(reports): add weekly attendance export

This reverts commit 3f6c908. The export timed out for tutors with more than
500 sessions; it will return with pagination (#91).
```

**Fixing bad messages**

| Bad | Better |
| --- | --- |
| `Fixed bug` | `fix(billing): round late fees to the nearest pesewa` |
| `update` | `docs(readme): add local database setup steps` |
| `WIP` | Squash into the commit it belongs to before review |
| `changes to StudentService` | `refactor(students): split StudentService into query and command services` |
| `Add login.` | `feat(auth): add email and password login` |
| `feat: Added tests` | `test(enrollment): cover capacity edge cases` |

Lint messages with `<skill-dir>/scripts/check_commit_msg.py` (or commitlint in JavaScript
projects). PR titles follow the same format because squash merges use them as the commit header.

## 7. Keeping a branch up to date

- **My own branch** (no one else has pulled it): `git fetch origin && git rebase origin/main`,
  rerun the tests, then push with `--force-with-lease --force-if-includes` after the user approves
  the push.
- **A shared branch**: `git merge origin/main` instead. Never rebase history others have.
- Update before opening the PR, when conflicts appear, or when `main` has something the branch
  needs; not constantly.
- On `main`, always `git pull --ff-only`.

## 8. Resolving conflicts

- Understand both sides before editing: `git diff`, `git log --merge -p -- <file>`, and the three
  versions `git show :1:<file>` (common base), `:2:` (ours), `:3:` (theirs). With
  `merge.conflictStyle = zdiff3`, conflict hunks also show the base version.
- **During a rebase, "ours" is the branch being rebased onto and "theirs" is my commit being
  replayed**, the reverse of a merge.
- Resolve by meaning, never by blindly taking one side of code. Afterwards run the formatter,
  build and tests.
- For lockfile conflicts, take either side and regenerate with the package manager; never
  hand-merge a lockfile.
- `rerere` (reuse recorded resolution) replays resolutions you've already made.
- When unsure, back out: `git rebase --abort` or `git merge --abort`.

## 9. Cleaning up history before review

Only on branches that are mine and not yet reviewed (or with reviewers informed):

- Squash WIP and fix-up commits into the commits they belong to; reword unclear messages; order
  commits so each builds on the last.
- Fold a change into an earlier commit: `git commit --fixup=<sha>`, then
  `git rebase --autosquash origin/main` (Git 2.44+), or on older Git
  `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash origin/main`.
- Change the last commit: `git commit --amend` (add `--no-edit` to keep the message).
- Reword an older commit without an editor: create an empty commit whose first line is
  `amend! <exact subject of the target>` and whose remaining paragraphs are the new message, then
  autosquash as above.

  ```bash
  # target commit subject: "feat(students): add csv import"
  printf 'amend! feat(students): add csv import\n\nfeat(students): import students from CSV files\n\nExplain why here.\n' > /tmp/msg
  git commit --allow-empty -F /tmp/msg
  GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash origin/main
  ```

- Split a commit: `git reset HEAD~1`, then re-commit in parts with explicit paths; for parts of a
  single file, write a patch and stage it with `git apply --cached <patch>`.
- Git 2.54 adds an experimental `git history reword` and `git history split` for targeted edits;
  both are interactive, so they suit a human at a terminal rather than an agent.

## 10. Pushing

- First push of a branch: `git push -u origin <branch>` (or set `push.autoSetupRemote`).
- **The user's standing rule: show the commit message(s) and a one-line summary, and push only
  after approval.**
- Never push directly to `main`. Never `--force`; on my own branch use
  `--force-with-lease --force-if-includes`, which refuses to overwrite work I haven't seen.
- If push protection blocks a secret, never bypass it. Remove the secret, rewrite the unpushed
  commit, and treat a real credential as leaked (rotate it).

## 11. Merging

| Strategy | Use when | Result |
| --- | --- | --- |
| Squash and merge (default) | Short-lived feature branches | One Conventional Commit per PR on `main`, linear history, trivial to revert |
| Rebase and merge | Each commit in the PR is curated, atomic and meaningful on its own | Linear history that keeps the individual commits |
| Merge commit | Long-running integration, merging a release branch back, preserving the shape of a series | Non-linear history that records the merge |

- Pick one per repository and configure GitHub to match: allow only that method, use the PR title
  as the default squash commit message, delete head branches automatically, require linear
  history if squashing or rebasing.
- Before merging: CI green, required approvals, conversations resolved, branch up to date (or use
  a merge queue).
- After merging: `git switch main && git pull --ff-only`, delete the local branch with
  `git branch -d <branch>` (lowercase `-d` refuses to delete unmerged work), check that linked
  issues closed.

## 12. Hotfixes

When a shipped release has a bug:

1. If `main` is releasable, branch `fix/<issue>-<summary>` from `main` and follow the normal flow,
   then release a patch version.
2. If `main` holds unreleased work that cannot ship yet, branch from the release tag (or the
   `release/x.y` branch if one exists):

   ```bash
   git fetch --tags origin
   git switch -c fix/88-negative-invoice-total v1.4.2
   # failing test, fix, commit: fix(billing): never produce a negative invoice total
   ```

   Review it, tag `v1.4.3` from the fixed commit, release it, and bring the fix to `main` with
   `git cherry-pick -x <sha>` on a branch from `main` (the `-x` records where it came from).
3. Add the entry to the CHANGELOG under the patch version.

## 13. Releases and tags

- **SemVer 2.0.0**: MAJOR for breaking changes, MINOR for backward-compatible features, PATCH for
  backward-compatible fixes. `0.y.z` means initial development, where anything may change.
  Pre-releases look like `1.0.0-rc.1`.
- Conventional Commits map onto it: `fix` gives a patch, `feat` a minor, any breaking change a
  major.
- Tags are annotated, and signed where possible: `git tag -a v1.4.0 -m "v1.4.0"` (or `-s`). Push a
  tag explicitly, after approval: `git push origin v1.4.0`. Never move or delete a published tag;
  release a new version instead. GitHub's immutable releases setting enforces this.
- **CHANGELOG.md** follows Keep a Changelog: an `## [Unreleased]` section at the top; each release
  as `## [1.4.0] - 2026-12-11` with `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed` and
  `Security` sections; written for humans, not pasted from `git log`.
- Publish a GitHub Release from the tag, with notes (PR titles can seed them), artefacts and
  checksums; mark pre-releases as such.
- Automate once releases are regular: release-please, semantic-release or changesets; JReleaser
  for Java.

## 14. Undo and recovery

| I want to | Command | Notes |
| --- | --- | --- |
| Discard unstaged edits to a file | `git restore <file>` | Destroys uncommitted work: confirm first |
| Unstage a file | `git restore --staged <file>` | Safe |
| Fix the last commit's message | `git commit --amend -m "..."` | Rewrites: only before pushing, or on my own branch |
| Add a forgotten file to the last commit | `git add <file> && git commit --amend --no-edit` | Same caveat |
| Undo the last commit but keep its changes | `git reset --soft HEAD~1` | Local commits only |
| Undo a pushed commit on a shared branch | `git revert <sha>` | Safe; creates an inverse commit |
| Revert a merge commit | `git revert -m 1 <merge-sha>` | Keeps the first parent's line |
| Recover a lost commit or deleted branch | `git reflog`, then `git branch rescue/<name> <sha>` | By default the reflog keeps unreachable commits for 30 days |
| Move uncommitted work to a new branch | `git switch -c <new-branch>` | Uncommitted changes come along |
| Undo commits made on local `main` by mistake (not pushed) | `git branch feat/x` then `git reset --hard origin/main` then `git switch feat/x` | Confirm there is no uncommitted work first |
| Set work aside briefly | `git stash push -m "msg"`, later `git stash pop` | Name stashes; don't let them pile up |
| Find the commit that broke something | `git bisect start`, `git bisect bad`, `git bisect good <sha>`, `git bisect run <test command>` | Needs a reliable test command |
| See why a line changed | `git log -L <start>,<end>:<file>`, `git blame -w -C <file>` | |
| Stop tracking a file but keep it locally | `git rm --cached <file>`, then add it to `.gitignore` | Remains in history |
| Remove a leaked secret from history | Rotate it first; then `git filter-repo --path <file> --invert-paths` | Rewrites all history: explicit user approval and a coordinated force-push |

## 15. Repository hygiene

- Commit a `.gitignore` before the first code commit. Build it from the github/gitignore templates
  for the languages, editors and operating systems in use, plus `.env`, logs and coverage output
  (baseline in `assets/repo-template/gitignore`).
- Commit a `.gitattributes` that normalises line endings (`* text=auto eol=lf`), keeps Windows
  scripts CRLF, marks binaries, and marks generated files `linguist-generated`.
- Keep large binaries out of git. Use Git LFS for assets that must be versioned; never commit
  dependency folders, build artefacts, datasets or media.
- Don't commit IDE metadata (`.idea/`, `*.iml`, personal `.vscode/` files); sharing
  `.vscode/extensions.json` or project-wide settings deliberately is fine.
- Name the default branch `main`.
- Prune merged branches regularly: `git fetch --prune`, then delete merged local branches after
  reviewing the list from `git branch --merged main`.

## 16. Recommended git configuration

A ready-to-include file lives at `assets/repo-template/gitconfig.recommended`. Changing a user's
git configuration needs their consent; suggest it, don't apply it.

| Setting | Why | Needs |
| --- | --- | --- |
| `init.defaultBranch = main` | Modern default name | |
| `pull.ff = only` | `git pull` never creates surprise merges | |
| `push.autoSetupRemote = true` | First push sets upstream automatically | Git 2.37 |
| `fetch.prune = true` | Removes stale remote-tracking branches | |
| `rebase.autoStash = true` | Rebase with a dirty tree without losing work | |
| `rebase.updateRefs = true` | Keeps stacked branches in sync during rebases | Git 2.38 |
| `rerere.enabled = true` | Reuses conflict resolutions | |
| `merge.conflictStyle = zdiff3` | Shows the base version in conflict hunks | Git 2.35 |
| `diff.algorithm = histogram` | Clearer diffs for moved code | |
| `diff.colorMoved = default` | Highlights moved lines in diffs | |
| `commit.verbose = true` | Shows the diff while writing the message | |
| `commit.template = ~/.gitmessage.txt` | Prompts for a good message | |
| `branch.sort = -committerdate` | Recent branches first | |
| `tag.sort = version:refname` | `v1.10.0` sorts after `v1.9.0` | |
| `help.autocorrect = prompt` | Offers to run the intended command | |

Line endings belong in each repository's `.gitattributes`; on Windows also set
`core.autocrlf = true`, elsewhere `input`.

## 17. Signing commits

SSH signing (Git 2.34+) is the simplest way to get the Verified badge:

```bash
git config --global gpg.format ssh
git config --global user.signingkey ~/.ssh/id_ed25519.pub
git config --global commit.gpgsign true
git config --global tag.gpgSign true
```

Add the same public key to GitHub as a *signing* key. This changes global configuration, so only
with the user's consent.

## 18. Mechanics for non-interactive environments

| Task | Non-interactive way |
| --- | --- |
| Commit with a full message | Write it to a file, then `git commit -F <file>` (avoids shell quoting problems with backticks and `$`); or several `-m` flags, one per paragraph |
| Stage part of a file | Write a patch (`git diff <file> > /tmp/part.patch`), trim it, `git apply --cached /tmp/part.patch` |
| Fold a fix into an earlier commit | `git commit --fixup=<sha>`, then `git rebase --autosquash <base>` (Git 2.44+) or `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash <base>` |
| Reword an older commit | The `amend!` commit technique in section 9 |
| Run a check at every commit of a branch | `git rebase --exec '<cmd>' <base>` (needs no editor; stops at the first failure) |
| Continue a rebase | `GIT_EDITOR=true git rebase --continue` |
| Merge without an editor | `git merge --no-edit <branch>` |
| Avoid the pager | `git --no-pager log ...` or `GIT_PAGER=cat` |
| Inspect history | `git --no-pager log --oneline --graph --decorate -20` |

Check `git --version` before relying on newer behaviour.

## 19. Command quick reference

```bash
# start
git switch main && git pull --ff-only && git switch -c fix/57-null-tutor-email
# look before committing
git status && git diff && git add <paths> && git diff --staged
python3 <skill-dir>/scripts/preflight.py
git commit -F /tmp/commit-msg.txt
python3 <skill-dir>/scripts/check_commit_msg.py --range origin/main..HEAD
git rebase --exec './mvnw -q verify' origin/main   # every commit builds and passes
# update my branch
git fetch origin && git rebase origin/main
# after the user approves the commit messages
git push -u origin fix/57-null-tutor-email        # or --force-with-lease --force-if-includes after a rebase
# release
git tag -a v1.4.3 -m "v1.4.3" && git push origin v1.4.3
```
