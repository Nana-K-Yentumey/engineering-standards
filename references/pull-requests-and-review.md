# Pull requests and code review

A pull request is a request for someone's time and trust. Make it easy to review, and review
others' work the way you would want yours reviewed: promptly, specifically and kindly.

## Contents

1. What makes a good PR
2. Writing the description
3. Self-review before requesting review
4. During review, as the author
5. The standard for approving
6. What to look for, in order
7. Writing review comments
8. Reviewing AI-generated code, including my own
9. Merging the PR
10. Checklists

---

## 1. What makes a good PR

- **Small and focused**: one logical change, ideally under about 200 changed lines and rarely over
  about 400, not counting lockfiles, generated code and snapshots. Review quality falls off
  sharply as size grows. Split bigger work into stacked PRs or ship it behind a feature flag.
- **The title is a Conventional Commit header**, because a squash merge turns it into the commit
  on `main`: `feat(enrollment): reject enrollment when the session is full`.
- **Linked to its issue** (`Closes #57`).
- **Complete**: builds, passes CI, includes its tests and documentation updates.
- **Clean**: no unrelated formatting, renames or "while I was here" fixes.
- **Draft first** when you want early feedback on direction; mark it ready when it is done.

## 2. Writing the description

Use the template in `assets/repo-template/github/PULL_REQUEST_TEMPLATE.md`. It asks for:

- **What and why**: the problem, the chosen solution, and alternatives considered.
- **Notable changes**: a short list, with the risky parts called out.
- **How it was tested**: commands run, tests added, manual steps; screenshots or recordings for
  UI changes; sample requests and responses for APIs.
- **Risk and rollback**: impact, migrations, feature flags, how to undo it.
- **Breaking changes and migration notes**, if any.
- **Where reviewers should start**, and open questions.

Write for a reviewer who has none of your context, and for the future reader who finds this PR
from `git blame`.

## 3. Self-review before requesting review

- Read the diff in the PR's "Files changed" view as if a stranger wrote it. Most problems are
  visible there that were invisible in the editor.
- Walk the Definition of Done in SKILL.md; run
  `python3 <skill-dir>/scripts/preflight.py --base origin/main`.
- CI is green before asking anyone to look.
- Explain non-obvious decisions: in the code if they concern the code's future readers, in a PR
  comment if they concern only this change.

## 4. During review, as the author

- Answer every comment: make the change, or explain why not. Ask when a comment is unclear.
- Don't relitigate what the style guide or formatter already decides.
- Push follow-up commits during review so reviewers can see what changed. If a rebase is needed,
  say so before force-pushing.
- By default the reviewer resolves their own threads; follow the team's convention if it differs.
- Re-request review once everything is addressed.
- If a thread goes back and forth more than twice, talk directly, then record the outcome in the PR.
- Separate yourself from the code: feedback on code is not feedback on you.

## 5. The standard for approving

From Google's engineering practices, which most strong teams share:

- Approve once the change clearly improves the overall health of the code, even if it isn't
  perfect. There is no perfect code, only better code.
- Technical facts and data outweigh opinions and preferences.
- The style guide is the authority on style. Where it is silent, ask for consistency with the
  existing code; if there is no precedent, accept the author's choice.
- Judge design choices on engineering principles. If the author shows several approaches are
  equally valid, accept theirs.
- Mark optional points as non-blocking so the author knows they may skip them.
- Don't approve changes that make code health worse, except in a genuine emergency.
- Respond quickly (within one business day at most); slow reviews slow the whole team.
- When author and reviewer disagree, discuss; if that fails, escalate to a tech lead. A PR should
  never stall silently.

## 6. What to look for, in order

1. **Design**: does this belong here, fit the architecture, and sit at the right level of
   abstraction? Is it over-engineered?
2. **Functionality**: does it do what was intended, for users and callers? Edge cases,
   concurrency, error paths.
3. **Complexity**: could it be simpler? Would a new team member understand it quickly?
4. **Tests**: correct, meaningful, would fail if the code broke, cover edge cases; none weakened
   or skipped.
5. **Security and privacy**: inputs, authorisation, secrets, logging, dependencies
   (references/security.md section 13).
6. **Naming**: clear, consistent with the domain and the codebase.
7. **Comments**: explain why; no stale or narrating comments.
8. **Style**: per the formatter and style guide; automate it rather than nitpicking by hand.
9. **Documentation**: README, API docs, CHANGELOG, ADRs updated.
10. **Operational concerns**: logging and metrics, performance traps, backward compatibility,
    migration safety, new dependencies and their licences.
11. **Every line** of hand-written code, in the context of the whole file and system, not only
    the diff.
12. **What was done well**: say so.

## 7. Writing review comments

Use Conventional Comments so intent is unambiguous: `<label> [decorations]: <subject>`, then the
reasoning.

| Label | Meaning |
| --- | --- |
| `praise:` | Something done well; sincere, never filler |
| `nitpick:` | Trivial preference; non-blocking by nature |
| `suggestion:` | A proposed improvement; say what and why |
| `issue:` | A specific problem; pair it with a suggestion where possible |
| `todo:` | A small, necessary change |
| `question:` | A possible concern you're unsure about |
| `thought:` | An idea worth considering; non-blocking |
| `chore:` | A process task needed before merging (for example, update the changelog) |
| `note:` | Information for the reader; non-blocking |

Decorations: `(blocking)`, `(non-blocking)`, `(if-minor)`, and topic tags such as `(security)`,
`(test)`, `(performance)`.

```text
issue (blocking, security): `email` is concatenated into the SQL string, so a crafted address
can change the query. Please bind it as a PreparedStatement parameter.

question: Can two requests enroll into the same session at the same moment? If so, both could
pass the capacity check. A conditional UPDATE on the session row would make it atomic.

suggestion (non-blocking): Extracting the fee rules into a FeePolicy would let the sibling
discount be tested on its own.

nitpick: `res` -> `invoices` would read better.

praise: The regression test reproduces the original report exactly. Very easy to trust this fix.
```

Tone: comment on the code, not the person; explain the why; offer an alternative; prefer a
question when unsure; be specific; no sarcasm; use non-blocking `thought:` comments for mentoring.

## 8. Reviewing AI-generated code, including my own

AI output often looks finished before it is correct, so review it as a skeptic. Apply this
protocol to code I generate before I hand it over, and to AI-generated PRs from anyone.

**1. Functional checks first.** It compiles, all tests pass, no new warnings; static analysis
and security scanning (CodeQL or the project's equivalent) are clean.

**2. Context and intent.** Does it solve the right problem? Does it follow the project's
conventions and architecture? Which existing feature or pattern should it have been modelled on?
Ground generation in the README, docs and recent PRs, and in trusted examples.

**3. Quality.** Readable, well named, sensibly sized. Could it be broken into smaller testable
units? Would it take longer to fix than to rewrite? Then rewrite.

**4. Dependencies.** Every new package exists on the official registry under that exact name
(not a hallucinated or look-alike name), is actively maintained, comes from a reputable source,
has a compatible licence, and doesn't duplicate something already in the project.

**5. AI-specific pitfalls.**

- Invented APIs, methods, config keys, CLI flags or versions.
- Ignored constraints from the task ("no new dependencies", "keep the public API").
- Logic that looks right but doesn't match the intent.
- Tests deleted, skipped, weakened, or special-cased in production code.
- Errors swallowed or replaced with defaults.
- Insecure patterns: string-built SQL, missing authorisation checks, unencoded output, secrets,
  unsanitised log lines.
- Helpers duplicating existing code; new idioms where the codebase has established ones.
- Over-engineering: abstractions, options and layers nobody asked for.
- Narration comments and leftovers.

**6. Questions to answer explicitly** (adapted from GitHub's guidance on reviewing AI code):

- Which functional tests for this change are missing?
- What vulnerabilities or security issues could it introduce?
- How does it align with the project's architecture, and which established patterns did it follow?
- What assumptions does it make about business logic, design preferences or user behaviour?
- What are its limitations, edge cases and failure modes?
- What needs human judgment or domain expertise to evaluate?
- If a failing test was changed or removed: why, and how could the code be fixed instead?

**7. Collaboration and automation.** Complex or sensitive changes (authentication, payments,
cryptography, data migrations) get a human reviewer. CI runs lint, tests, coverage, code scanning
and dependency review. An AI reviewer can pre-screen a draft against these standards, but a human
approves the merge.

## 9. Merging the PR

- Follow the team's convention on who merges; commonly the author, after approval.
- With squash merges, edit the final commit message: keep the Conventional Commit title, write a
  short body, and delete the auto-generated list of WIP commit titles.
- Delete the branch, confirm the linked issue closed, and check the deployment or release if the
  merge triggers one.

## 10. Checklists

**Author, before requesting review**

- [ ] One logical change; small enough to review in one sitting
- [ ] Title is a Conventional Commit header; issue linked
- [ ] Description covers what, why, how tested, risk and rollback
- [ ] Tests added or updated, and the full suite passes in CI
- [ ] Docs, CHANGELOG and ADRs updated where needed
- [ ] Self-reviewed in the PR diff view; `preflight.py --base origin/main` clean
- [ ] No unrelated changes, secrets, debug output or leftovers

**Reviewer**

- [ ] I understand what the change is for and why
- [ ] Design, functionality, complexity and tests checked before style
- [ ] Security checklist applied where relevant
- [ ] Every comment labelled, with its blocking status clear
- [ ] At least one sincere `praise:` where earned
- [ ] Responded within a business day
