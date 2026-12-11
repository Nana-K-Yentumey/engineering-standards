# Shell, Dockerfiles, CI workflows and infrastructure code

Glue code and configuration run with real credentials against real systems. They deserve the
same rigour as application code: linting, review, pinning and least privilege.

## Contents

1. Bash scripts
2. Dockerfiles and images
3. Docker Compose for local development
4. GitHub Actions workflows
5. YAML pitfalls
6. Terraform and other infrastructure code
7. Checklist

---

## 1. Bash scripts

- Use Bash for short glue (roughly under 100 lines, little logic). Anything with data structures,
  parsing or real branching belongs in Python.
- Start strict, and know what each flag does:

  ```bash
  #!/usr/bin/env bash
  # Backs up the Bright Path database to a timestamped, compressed dump.
  set -Eeuo pipefail   # exit on errors, unset variables and failed pipeline stages

  readonly BACKUP_DIR="${BACKUP_DIR:-./backups}"

  usage() {
    echo "Usage: $(basename "$0") <database-url>" >&2
  }

  require() {
    command -v "$1" >/dev/null 2>&1 || { echo "error: '$1' is required" >&2; exit 1; }
  }

  main() {
    [[ $# -eq 1 ]] || { usage; exit 2; }
    require pg_dump
    local database_url="$1"
    local work_dir
    work_dir="$(mktemp -d)"
    trap 'rm -rf "$work_dir"' EXIT

    mkdir -p "$BACKUP_DIR"
    local target="$BACKUP_DIR/brightpath-$(date -u +%Y%m%dT%H%M%SZ).dump"
    pg_dump --format=custom --file="$work_dir/db.dump" "$database_url"
    mv "$work_dir/db.dump" "$target"
    echo "Backup written to $target" >&2
  }

  main "$@"
  ```

- Quote every expansion (`"$var"`, `"$@"`); use `[[ ... ]]` and `$(...)`.
- `local` variables in functions, `readonly` constants; lowercase for locals, uppercase for
  exported or environment variables.
- Messages and errors to stderr; meaningful exit codes; a usage message.
- Clean up with `trap ... EXIT`; create temporary files with `mktemp`.
- Never parse `ls`; iterate with globs or `find ... -print0 | while IFS= read -r -d '' path`.
- No `eval`; no `sudo` inside scripts; make scripts safe to re-run.
- ShellCheck must pass (in CI); format with `shfmt`.

## 2. Dockerfiles and images

- Official, minimal base images (distroless, `-slim`; Alpine only if musl is acceptable), pinned
  to an exact version, and by digest for production (`eclipse-temurin:25-jre@sha256:...`). Never
  `latest`. Let Dependabot update the pins.
- Multi-stage builds: compile with the full toolchain, ship only the runtime and the artefact.
- Order for caching: copy dependency manifests, install dependencies, then copy the source.
- A `.dockerignore` excludes `.git`, build output, `node_modules`, `.env` and secrets.
- Run as a non-root user with a numeric UID.
- No secrets in layers, `ARG` or `ENV`; use BuildKit secret mounts at build time and environment
  variables at run time.
- `apt-get update && apt-get install -y --no-install-recommends ... && rm -rf /var/lib/apt/lists/*`
  in a single `RUN`.
- `COPY` rather than `ADD`; no `curl | sh`.
- Exec-form `ENTRYPOINT` so signals reach the process; one process per container.
- For the JVM, size the heap relative to the container (`-XX:MaxRAMPercentage=75`) rather than a
  fixed `-Xmx`.
- Add OCI labels (`org.opencontainers.image.source`, `.revision`, `.version`); lint with hadolint;
  scan with Trivy or Grype.

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:25-jdk AS build
WORKDIR /workspace
COPY mvnw pom.xml ./
COPY .mvn .mvn
RUN ./mvnw -B -ntp dependency:go-offline
COPY src src
RUN ./mvnw -B -ntp package -DskipTests

FROM eclipse-temurin:25-jre
WORKDIR /app
RUN useradd --system --uid 10001 app
# Assumes <finalName>app</finalName> in pom.xml; adjust the path to the real artefact name.
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "-jar", "/app/app.jar"]
```

Tests are skipped inside the image build only because CI has already run them on the same commit.

## 3. Docker Compose for local development

- `compose.yaml` runs the app and its dependencies (for example PostgreSQL) with pinned image
  versions, named volumes and health checks (`depends_on` with `condition: service_healthy`).
- Values come from a gitignored `.env`; `.env.example` documents them. No real credentials in
  compose files.

## 4. GitHub Actions workflows

- Trigger on `pull_request` and on `push` to `main`. Declare `permissions: contents: read` at the
  top and widen per job only where needed. Cancel superseded PR runs with `concurrency`. Give every
  job `timeout-minutes`.
- Pin every action to a full commit SHA with a version comment, and let Dependabot's
  `github-actions` ecosystem update them. Where available, add a workflow lockfile
  (`gh actions-lock`) so transitive action dependencies are pinned too.
- `actions/checkout` with `persist-credentials: false` unless the job pushes.
- Never put untrusted context straight into a script; route it through `env`:

  ```yaml
  - name: Greet the PR author
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    run: echo "Checking PR: $PR_TITLE"
  ```

- Expose secrets only to the steps that need them; never echo them; mask derived values with
  `::add-mask::`. Don't combine `pull_request_target` or `workflow_run` with untrusted checkouts.
- Run cheap checks (format, lint) before expensive ones; cache dependencies; upload test reports
  as artefacts when tests fail.
- Share logic through reusable workflows or composite actions instead of copy-pasting jobs.
- Lint workflows with actionlint; audit them with zizmor.

## 5. YAML pitfalls

- Two-space indentation, no tabs; lint with yamllint.
- Quote values a YAML 1.1 parser may coerce: `yes`, `no`, `on`, `off`, `y`, `n` become booleans,
  and `3.10` becomes the number `3.1`. Write `python-version: "3.10"`.

## 6. Terraform and other infrastructure code

- Pin `required_version` and `required_providers` in `versions.tf` and commit
  `.terraform.lock.hcl`.
- Remote state with locking; never commit `*.tfstate`, `.terraform/`, or `*.tfvars` that contain
  secrets.
- CI runs `terraform fmt -check`, `terraform validate`, tflint and a config scanner (Checkov or
  Trivy), and posts the `plan` on the PR. Apply only reviewed plans, from CI or by an authorised
  person.
- `snake_case` names; tag every resource (owner, environment, project, cost centre).
- Typed variables with descriptions and `validation` blocks; documented outputs; no hard-coded
  account ids or regions inside modules.
- Least-privilege IAM (no `*` actions or resources without a written reason), encryption on,
  private by default (no `0.0.0.0/0` ingress except a load balancer on 443).
- Secrets referenced from a secret manager, variables holding them marked `sensitive = true`.
- `lifecycle { prevent_destroy = true }` on critical stateful resources such as databases.
- Detect drift with a scheduled `plan`.

## 7. Checklist

- [ ] Scripts strict, quoted, ShellCheck-clean, with usage and cleanup
- [ ] Images pinned, multi-stage, non-root, secret-free, scanned, with a `.dockerignore`
- [ ] Workflows least-privilege, SHA-pinned, time-limited, free of untrusted interpolation
- [ ] YAML values that could be coerced are quoted
- [ ] Terraform versions and providers pinned, state remote and locked, plans reviewed, IAM least
      privilege
