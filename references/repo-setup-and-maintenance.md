# Repository setup, maintenance and portfolio polish

A repository is judged before anyone reads the code: by its README, its history, its checks and
its upkeep. Set those up on day one; they are much harder to retrofit.

## Contents

1. New repository checklist
2. A README that works in thirty seconds
3. Community and project files
4. Architecture docs and decision records
5. CI baseline
6. Protecting `main`
7. Keeping dependencies current
8. Releases
9. Maintenance cadence
10. Auditing an existing repository
11. Portfolio polish: what reviewers and hiring managers look at
12. Archiving and retiring

---

## 1. New repository checklist

Work through these in order; each step is a small commit or PR. Templates for most items are in
`assets/repo-template/`; files that need a leading dot are stored without it (see the Templates
section of SKILL.md), so add the dot when copying.

1. **Visibility and licence**: ask the user. MIT or Apache-2.0 suit portfolio and open-source work
   (Apache-2.0 adds an explicit patent grant). Without a licence, nobody may legally reuse the code.
2. **Initialise**: `git init -b main`, or create on GitHub with README, LICENSE and a language
   `.gitignore`.
3. **Hygiene files**: `.gitignore` (language template plus the baseline), `.gitattributes`,
   `.editorconfig`.
4. **Pin the toolchain**: Maven or Gradle wrapper and a Java release in the build file;
   `.python-version` and `requires-python`; `.nvmrc` and `engines`; versioned Docker base images.
5. **One command each** for build, format, lint, type check and test (`./mvnw verify`,
   `uv run pytest`, `npm test`), documented in the README.
6. **Configuration**: `.env.example` listing every variable; typed config validated at startup.
7. **Pre-commit hooks**: `.pre-commit-config.yaml` with gitleaks, formatting and linting, plus a
   `commit-msg` hook running `check_commit_msg.py`.
8. **CI**: run on pull requests and pushes to `main`, least-privilege, SHA-pinned actions.
9. **Dependabot**: the language ecosystem plus `github-actions` (and `docker` if used).
10. **Security**: SECURITY.md; enable secret scanning and push protection, Dependabot alerts and
    security updates, CodeQL default setup, private vulnerability reporting.
11. **Protect `main`** (section 6).
12. **Collaboration files**: PR template, issue forms, CONTRIBUTING.md; CODEOWNERS for teams;
    CODE_OF_CONDUCT.md for community projects.
13. **CHANGELOG.md** with an `Unreleased` section.
14. **docs/**: an architecture overview and ADR 0001 recording the first key decisions.
15. **GitHub metadata**: a one-line description, topics, a website or demo link, a social preview
    image.
16. **History from the start**: small, logical commits (`chore: initialize repository`,
    `build: add maven wrapper and project skeleton`, `feat(students): ...`). A single huge
    "initial commit" containing a finished project looks copied and hides how it was built.

## 2. A README that works in thirty seconds

Reviewers often spend a couple of minutes per project, so the top of the README carries the
weight. Template: `assets/repo-template/README.md`.

- **Title and one sentence** saying what it is and who it's for.
- **A few badges at most**: CI status, licence, maybe coverage or release. Not a wall of logos.
- **A screenshot, GIF or sample output** near the top.
- **Quick start in five commands or fewer**, tested from a fresh clone.
- **Features**, briefly.
- **Tech stack and why** each piece was chosen.
- **Architecture**: a diagram (Mermaid renders on GitHub) and a paragraph.
- **Configuration**: a table of environment variables.
- **Running the tests.**
- **Project structure**: the top-level folders and what they hold.
- **Design decisions and trade-offs**, linking the ADRs.
- **Limitations and roadmap**: honest status beats implied completeness.
- **Contributing, security, licence.**

Keep it true: a stale README is worse than a short one. Use relative links. Remove generator
boilerplate ("This project was bootstrapped with ...").

### What every README needs, by project type

Every project: what it is and who it's for; how to install and run it; how to run the tests;
current status and known limitations; licence. Then, by type:

| Project type | Also needs |
| --- | --- |
| Application or service | Configuration table, architecture overview, how to deploy and operate it (or a runbook link) |
| Library | Install line for the package registry, a minimal usage example, supported versions, a link to API docs, a CHANGELOG |
| Command-line tool | Usage synopsis with examples, exit codes, the configuration files it reads |
| Portfolio or learning project | Screenshot or sample output, design decisions and trade-offs, what I learned |
| Data or ML project | Data sources and their licences, how to reproduce the results, expected outputs |
| Infrastructure code | What it provisions, the credentials and permissions it needs, how to plan and apply safely |

### Keeping documentation true

- After a change to setup, follow the quick start from a clean checkout:
  `git worktree add --detach /tmp/docs-check HEAD`, run the steps there, then
  `git worktree remove /tmp/docs-check`. Report any step the environment couldn't run rather than
  assuming it works.
- Run `<skill-dir>/scripts/repo_audit.py`: it flags relative links in Markdown that point at
  missing files, and README commands that run or copy files that don't exist. Preflight checks
  links added to changed docs.
- Prefer showing to telling: commands, examples and sample output go visibly stale and get fixed;
  adjectives ("fast", "simple", "production-ready") go stale silently, so cut them.
- Put a version or date on anything time-sensitive ("as of v2.3"), and delete docs that no
  longer apply instead of leaving them to mislead.

## 3. Community and project files

| File | Purpose |
| --- | --- |
| LICENSE | Terms of reuse |
| CONTRIBUTING.md | Setup, workflow, branch and commit conventions, review process, expectations for AI-assisted contributions |
| SECURITY.md | Supported versions and how to report a vulnerability privately |
| CODE_OF_CONDUCT.md | Community projects (Contributor Covenant) |
| CHANGELOG.md | Human-readable release history |
| `.github/PULL_REQUEST_TEMPLATE.md` | Consistent PR descriptions |
| `.github/ISSUE_TEMPLATE/*.yml` | Structured bug reports and feature requests |
| `.github/CODEOWNERS` | Automatic reviewer assignment in teams |
| `.github/dependabot.yml` | Automated dependency updates |

GitHub's Insights → Community Standards page shows which of these a repository is missing.

## 4. Architecture docs and decision records

- `docs/architecture.md`: system context, main components, data flow and key technology choices.
  The first two levels of the C4 model are usually enough. Keep diagrams as code (Mermaid or
  PlantUML) so they are versioned and reviewed.
- **Architecture Decision Records** in `docs/adr/NNNN-short-title.md`, using the template in
  `assets/repo-template/docs/adr/0000-adr-template.md` (status, context, decision, alternatives,
  consequences). Write one when a decision is costly to reverse or someone will later ask "why".
  Accepted ADRs are never edited; a new ADR supersedes an old one.
- API docs: an OpenAPI description for HTTP APIs; Javadoc, pdoc or TypeDoc for libraries.
- Runbooks for anything that is operated in production.
- For a documentation site, organise pages by what the reader needs: tutorials, how-to guides,
  reference and explanation (the Diátaxis framework).
- Docs live next to the code and change in the same PR as the behaviour they describe.

## 5. CI baseline

Templates: `assets/repo-template/github/workflows/ci-*.yml` (copy one as `.github/workflows/ci.yml`).

- **Triggers**: `pull_request`, and `push` to `main`. Add a weekly `schedule` if drift is a risk.
- **Steps**: format check, lint and static analysis, type check, unit tests, integration tests
  (Testcontainers works on GitHub-hosted Ubuntu runners), build. Publish test reports and
  coverage.
- **Fast feedback**: cache dependencies, cancel superseded runs with `concurrency`, use a matrix
  only where it adds value (for example a library's supported runtime versions).
- **Security**: `permissions: contents: read`, actions pinned to full commit SHAs (or a workflow
  lockfile), `persist-credentials: false`, `timeout-minutes`, no secrets exposed to fork PRs.
- **Make the checks required** on `main` (section 6) and show the CI badge in the README.
- **Deployment, if any**: build the artefact once and promote it; deploy from `main` or tags;
  protected environments with approvals; OIDC to the cloud; smoke tests and a rollback plan.

## 6. Protecting `main`

Rulesets are free for public repositories; private repositories need a paid plan (GitHub Pro,
Team or Enterprise). Recommended branch ruleset for `main`:

- Restrict deletions and block force pushes.
- Require a pull request before merging. A solo developer can require zero approvals and still
  get the PR workflow; teams require at least one approval and CODEOWNERS review.
- Require status checks to pass (select the CI jobs) and require conversation resolution.
- Require linear history when using squash or rebase merges.
- Optionally require signed commits (only once every committer signs).
- Keep the bypass list empty, or limited to admins for emergencies.

Repository settings that go with it: allow squash merging only (or the chosen strategy), default
the squash message to the PR title and description, automatically delete head branches, always
suggest updating PR branches. Add a tag ruleset that stops `v*` tags being deleted or moved.

## 7. Keeping dependencies current

- Dependabot version updates weekly, grouping minor and patch updates into one PR per ecosystem;
  security updates on. Configure commit prefixes so its PRs follow Conventional Commits
  (`chore(deps): ...`, `ci(deps): ...`); see `assets/repo-template/github/dependabot.yml`.
- Merge green patch and minor updates promptly. For major versions, read the release notes and
  migration guide, and upgrade on a dedicated branch.
- Remove unused dependencies (`mvn dependency:analyze`, deptry for Python, knip or depcheck for
  JavaScript).
- Track runtime end-of-life dates (Java LTS releases, Python's yearly release cycle, Node LTS) and
  upgrade before support ends.

## 8. Releases

Follow references/git-workflow.md section 13. In addition: attach build artefacts with SHA-256
checksums to GitHub Releases, publish an SBOM for distributed software, and consider artifact
attestations for build provenance.

## 9. Maintenance cadence

| When | What |
| --- | --- |
| Every PR | CI green, docs updated, CHANGELOG `Unreleased` entry, no new warnings |
| Weekly | Merge Dependabot PRs; triage new issues and security alerts |
| Monthly | Update toolchain and build plugins; prune merged branches; check README accuracy; review stale PRs, issues and flaky tests |
| Each release | CHANGELOG section, tag, release notes, verify artefacts |
| Quarterly | Major dependency and runtime upgrades ahead of end-of-life; licence audit; run `<skill-dir>/scripts/repo_audit.py`; review branch protection, secrets and access; rotate long-lived credentials |
| Yearly | Revisit architecture docs and ADRs; archive projects that are no longer maintained |

## 10. Auditing an existing repository

1. Run `python3 <skill-dir>/scripts/repo_audit.py <path>` (add `--github` when an authenticated
   `gh` CLI is available, to check description, topics and branch protection).
2. Fix errors first, then warnings, then the nice-to-haves.
3. Group fixes into small themed PRs: `chore: add editorconfig and gitattributes`,
   `ci: pin actions and restrict token permissions`, `docs(readme): add quick start and
   architecture`.
4. Don't rewrite published history to tidy old commit messages. It breaks clones, forks and links,
   and needs explicit user approval even for a solo repository; good history from now on is
   visible on its own. The exception is a leaked secret, handled per references/security.md.

## 11. Portfolio polish: what reviewers and hiring managers look at

A resume says what someone has done; a GitHub profile shows how they work. Reviewers typically
skim the profile, open the pinned repositories, read the README, glance at structure, commits,
tests and CI, and may spend only a couple of minutes doing it.

**Profile**

- A bio that states a focus (for example backend, cloud and security engineering), location and
  links.
- A concise profile README: who you are, what you build, two or three highlighted projects. No
  badge walls or vanity statistics.
- Three to six pinned repositories, aligned with the roles you want: for instance an API backed by
  a database with tests and CI, an infrastructure-as-code or cloud project, a security tool or
  hardening exercise. Each has a description, topics and a link.

**Each pinned repository**

- A README per section 2, a green CI badge, real tests, a licence, releases.
- Clean history in Conventional Commits; issues and PRs that show the process, even when solo.
- A live demo, or a `docker compose up` quick start that works from a fresh clone.
- An architecture diagram and ADRs for the key decisions.
- A short "What I learned" and "Next steps" section, which shows judgment and growth.
- Professional signals: protected `main`, Dependabot, code scanning, SECURITY.md, signed commits.

**Authenticity**

- Interviewers probe whether candidates understand the code they show. Every line in a portfolio
  repository should be something its owner can explain and defend. When I help, I keep code
  idiomatic, explain non-obvious choices in PR descriptions and ADRs, and avoid cleverness the
  owner would struggle to reproduce.
- Disclose AI assistance where a programme, course or employer requires it.

**Avoid**

- Pinned forks with no changes, or tutorial clones without your own extension.
- Abandoned half-finished repositories with no status note: archive them, or add
  "Status: learning project, not maintained" at the top of the README.
- Committed `node_modules`, `target/`, `.idea/`, `.env`, or secrets.
- Broken demo links and READMEs that describe features that don't exist.

Contributions to other projects, even documentation fixes, plus constructive issue and PR
discussions, show collaboration, which a solo portfolio otherwise can't.

## 12. Archiving and retiring

- Archive repositories you no longer maintain: they become read-only but remain visible.
- Add a status line at the top of the README explaining the state and any successor project.
- Don't delete history that shows growth. The exception is history containing secrets: rotate
  them, then decide with the user whether to purge.
