# Security

Security is part of correctness. Code that works but can be abused does not work. Even the
strongest code models still produce vulnerable code in a meaningful share of security-sensitive
tasks, and Java is consistently the weakest language in those measurements, so I apply this file
deliberately rather than trusting my first draft.

## Contents

1. When this file applies
2. OWASP Top 10:2025 mapped to coding rules
3. Input handling and injection
4. Authentication and sessions
5. Authorisation
6. Secrets
7. Cryptography and data protection
8. Supply chain and dependencies
9. CI/CD and repository security
10. Configuration and deployment hardening
11. Building features on LLMs
12. Threat modelling in four questions
13. Security review checklist for a diff
14. Tools

---

## 1. When this file applies

Any change that touches: external input (HTTP, files, messages, CLI arguments, environment);
authentication or authorisation; SQL or any other query or template language; shell commands;
file paths; deserialisation or XML/YAML parsing; URLs fetched by the server; cryptography,
hashing or security-relevant randomness; secrets or configuration; logging of user data;
dependencies and lockfiles; CI workflows; Dockerfiles; infrastructure code and IAM.

## 2. OWASP Top 10:2025 mapped to coding rules

The Top 10 is an awareness document, not a complete standard; use OWASP ASVS when a project needs
a verification checklist.

| ID | Category | What it looks like in code | Core rules |
| --- | --- | --- | --- |
| A01 | Broken Access Control (now includes SSRF) | Missing ownership checks (IDOR), UI-only restrictions, permissive CORS, server fetching user-supplied URLs | Deny by default; authorise every request server-side, per object; allowlist outbound destinations |
| A02 | Security Misconfiguration | Debug on in production, default credentials, verbose errors, public buckets, missing security headers | Secure defaults, hardened config, automated config checks |
| A03 | Software Supply Chain Failures | Vulnerable, malicious or hallucinated packages; compromised CI actions; unpinned dependencies | Lockfiles, pinning, verification before adding, automated updates, least-privilege CI |
| A04 | Cryptographic Failures | Plaintext sensitive data, MD5/SHA-1, hard-coded keys, `Math.random()` tokens | TLS everywhere, vetted libraries, proper password hashing, CSPRNG, managed keys |
| A05 | Injection | String-built SQL, shell commands with input, unescaped HTML (XSS), template and log injection | Parameterise, encode for the output context, keep input away from interpreters |
| A06 | Insecure Design | Business logic abuse (unlimited retries, coupon reuse), no rate limits, no threat model | Threat-model new features, write abuse-case tests, add limits |
| A07 | Authentication Failures | Hand-rolled login, weak password storage, session fixation, no rate limiting | Use proven frameworks or an identity provider, MFA, rate limits, sound session handling |
| A08 | Software or Data Integrity Failures | Native deserialisation of untrusted data, unsigned updates, unverified artefacts | Safe data formats, verify signatures and checksums |
| A09 | Security Logging and Alerting Failures | No record of failed logins or denied access, no alerts, secrets in logs | Log security events safely and alert on them |
| A10 | Mishandling of Exceptional Conditions | Failing open, leaking internals in errors, unhandled exceptions, resource exhaustion | Fail closed, generic error responses, handle every error, bound resources |

## 3. Input handling and injection

**Validate** at the boundary (type, length, format, range, allowlists). See
references/errors-and-logging.md section 6.

**SQL**: always parameterise. Never concatenate or format input into SQL, not even "just numbers".
Identifiers (sort column, direction) cannot be parameters, so map user choices to an allowlist.

```java
// Vulnerable: input becomes SQL
String sql = "SELECT id, name FROM student WHERE email = '" + email + "'";

// Safe: input stays data
String sql = "SELECT id, name FROM student WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    // ...
}

// Identifiers come from an allowlist, never from the request directly
private static final Map<String, String> SORT_COLUMNS =
        Map.of("name", "name", "created", "created_at");
String orderBy = SORT_COLUMNS.getOrDefault(requestedSort, "name");
```

JPQL, HQL, Mongo queries and Elasticsearch DSL are injectable in the same way when built from
strings.

**Operating-system commands**: avoid shelling out. If unavoidable, pass an argument list
(`new ProcessBuilder(List.of("convert", inputPath, outputPath))`, `subprocess.run([...])` without
`shell=True`), validate each argument, and put `--` before user-supplied arguments.

**File paths**: never use input as a path directly. Generate names yourself, or resolve and verify
the result stays inside the base directory:

```java
Path resolved = baseDirectory.resolve(requestedName).normalize();
if (!resolved.startsWith(baseDirectory)) {
    throw new InvalidRequestException("Path escapes the upload directory: " + requestedName);
}
```

**Cross-site scripting**: encode output for its context (HTML body, attribute, JavaScript, URL).
Rely on auto-escaping templates (Thymeleaf `th:text`, Jinja2 autoescape, JSX). Avoid `innerHTML`,
`dangerouslySetInnerHTML`, `th:utext` and `|safe` unless the content passes a vetted sanitiser
such as DOMPurify. Add a Content-Security-Policy.

**Deserialisation**: never use Java native serialisation (`ObjectInputStream`), Python `pickle`
or `marshal` on untrusted data. Don't enable Jackson default typing for untrusted input. Use
`yaml.safe_load`.

**XML**: disable DTDs and external entities (XXE). In Java set
`disallow-doctype-decl` to true on the parser factory; in Python use `defusedxml`.

**Server-side requests (SSRF)**: fetch only allowlisted schemes and hosts; after DNS resolution,
reject private, loopback and link-local addresses (including cloud metadata at
`169.254.169.254`); disable redirects or re-validate each hop.

**Expression and template engines**: never evaluate input with `eval`, SpEL, OGNL, or a template
engine.

**Regular expressions on input**: limit input length and avoid nested quantifiers that can
backtrack catastrophically (ReDoS).

**Mass assignment**: bind requests to dedicated DTOs with explicit fields, never directly to
entities (a request must not be able to set `isAdmin`).

**File uploads**: check type by content, cap size, store outside the web root under generated
names, scan when the risk warrants it.

**Browser protections**: CSRF protection for cookie-authenticated state changes (framework tokens,
`SameSite` cookies); CORS limited to known origins (never `*` with credentials); security headers
(Content-Security-Policy, Strict-Transport-Security, `X-Content-Type-Options: nosniff`,
`frame-ancestors`, Referrer-Policy); redirects only to allowlisted targets.

**Logs**: neutralise CR/LF in user-supplied values (log injection, CWE-117).

## 4. Authentication and sessions

- Use the framework's authentication (Spring Security, Django, Auth.js) or an OpenID Connect
  identity provider. Never hand-roll login, token or session logic.
- Store passwords with Argon2id (preferred), scrypt or bcrypt using the parameters in the OWASP
  Password Storage Cheat Sheet; PBKDF2 only when FIPS compliance requires it. Never MD5, SHA-1 or
  a bare SHA-256. Note bcrypt ignores input beyond 72 bytes.
- Follow NIST SP 800-63B for password policy: favour length, check against breached-password
  lists, no arbitrary composition rules or forced periodic rotation.
- Offer MFA for sensitive accounts. Rate-limit and back off on failed logins. Use one generic
  failure message ("Invalid email or password") so accounts cannot be enumerated.
- Sessions: `Secure`, `HttpOnly`, `SameSite` cookies; a new session id at login; server-side
  invalidation at logout; idle and absolute timeouts.
- JWTs: verify the signature with the expected algorithm (reject `none`), check `exp`, `iss` and
  `aud`, keep lifetimes short, and put nothing secret in the payload (it is only encoded).
- Password-reset tokens: random, single-use, short-lived, and the reset flow doesn't reveal whether
  an account exists.

## 5. Authorisation

- Deny by default. Enforce on the server for every request, in the service layer, not by hiding
  buttons in the UI.
- Check access to each object (broken object-level authorisation, IDOR): the query or check
  includes the caller, for example `WHERE id = ? AND owner_id = ?`.
- Check permission for each operation by role or policy, defined in one central place (method
  annotations, middleware, a policy engine).
- Never trust user ids or roles sent by the client.
- Test negative paths: every role that must not access a resource gets 403 (or 404 to avoid
  disclosure).
- Least privilege for users, service accounts, database roles, cloud IAM and CI tokens.

## 6. Secrets

- Secrets never appear in source, committed config, tests, logs, screenshots, issue trackers,
  commit messages, container images or frontend bundles.
- Supply them at runtime from environment variables or a secret manager (AWS Secrets Manager or
  SSM Parameter Store, GCP Secret Manager, Azure Key Vault, HashiCorp Vault). In CI use the
  platform's secrets and, for cloud deploys, OIDC federation instead of long-lived keys.
- Local development: `.env` is gitignored; `.env.example` (committed) lists every variable with a
  placeholder; the README explains them.
- Defence in depth: a gitleaks pre-commit hook, GitHub secret scanning and push protection (push
  protection for users is on by default for public repositories).
- **If a secret leaks**: (1) revoke or rotate it immediately and assume it was used, because
  public repositories are scraped within minutes; (2) check the provider's logs for misuse; (3)
  remove it from the code; (4) purge it from history with `git filter-repo` only after rotation,
  coordinating the force-push with the user; (5) add the guardrail that would have stopped it.
- Separate secrets per environment, scope them narrowly, rotate them on a schedule.

## 7. Cryptography and data protection

- TLS for all traffic, internal included. Never disable certificate verification
  (`verify=False`, trust-all `TrustManager`), not even temporarily.
- Use high-level, vetted libraries (Google Tink, libsodium or PyNaCl, Python `cryptography`)
  instead of raw primitives. For symmetric encryption, AES-GCM or ChaCha20-Poly1305 with unique
  nonces.
- Integrity: SHA-256 or stronger; HMAC for message authentication; MD5 and SHA-1 never for
  security.
- Security-relevant randomness (tokens, ids, salts) comes from a CSPRNG: `SecureRandom`,
  Python `secrets`, Web Crypto `crypto.getRandomValues` or `crypto.randomUUID()`. Never
  `java.util.Random`, Python `random`, or `Math.random()`.
- Compare secrets in constant time: `MessageDigest.isEqual`, `hmac.compare_digest`,
  `crypto.timingSafeEqual`.
- Keys live in a key management service or secret manager, are rotated, and are never hard-coded.
- Data protection: collect only what is needed, set retention limits, encrypt sensitive fields
  at rest where appropriate, mask them in interfaces and logs, and respect the applicable law
  (for example GDPR, or Ghana's Data Protection Act, 2012).

## 8. Supply chain and dependencies

- Fewer dependencies mean a smaller attack surface. Prefer the standard library, then
  well-maintained, widely used packages from reputable publishers.
- **Verify before adding.** Language models invent plausible package names, and repeat the same
  invented names, which makes registering them an attack ("slopsquatting"). Check the exact name
  on the official registry, the linked source repository, maintainers, release history, download
  counts, open security issues and licence.
- **Licences**: confirm compatibility with the project's licence. Strong copyleft (GPL, and AGPL
  with its network clause) can be incompatible with permissive or proprietary projects; a package
  with no licence is all rights reserved.
- **Pin and lock**: commit lockfiles and install deterministically in CI (`npm ci`,
  `uv sync --locked`). Maven has no lockfile: pin every dependency and plugin version explicitly,
  no version ranges, no SNAPSHOT dependencies in releases; Gradle can add dependency verification
  metadata.
- **Automate updates and scanning**: Dependabot or Renovate for version and security updates;
  `pip-audit`, `npm audit`, OWASP Dependency-Check or `osv-scanner`; Trivy or Grype for images.
  Read changelogs before accepting major upgrades.
- **Tools and installers**: never `curl | bash`; verify checksums or signatures; pin container
  base images (by digest in production). Be wary of packages with install scripts.
- Generate an SBOM (CycloneDX or SPDX) for software you distribute.

## 9. CI/CD and repository security

GitHub Actions:

- Declare `permissions: contents: read` at the top of every workflow and grant more per job only
  where needed.
- Pin third-party actions to a full-length commit SHA with a version comment
  (`uses: owner/action@<40-char sha> # v1.2.3`). Tags can be moved: in March 2025 the
  `tj-actions/changed-files` compromise rewrote tags to run a secret-stealing payload in thousands
  of pipelines. Where available, also adopt workflow lockfiles (`gh actions-lock` writes
  `.github/workflows/actions.lock`, generally available since October 2026), which pin transitive
  action dependencies too. Let Dependabot keep the pins current.
- `actions/checkout` with `persist-credentials: false` unless the job must push.
- Never interpolate untrusted context (`${{ github.event.issue.title }}`, PR bodies, branch names)
  directly in a `run:` script; pass it through `env:` and quote it.
- Avoid `pull_request_target` together with a checkout of the PR's code.
- Use OIDC to reach cloud providers, environments with protection rules for deployments, and
  `timeout-minutes` on jobs. Lint workflows with `actionlint` and `zizmor`.

Repository:

- Protect `main` with a ruleset or branch protection: require a PR and passing status checks,
  block force-pushes and deletion, require linear history; in teams, require reviews and
  CODEOWNERS approval. (Rulesets are free for public repositories; private repositories need a
  paid plan.)
- Turn on secret scanning with push protection, Dependabot alerts and security updates, CodeQL
  code scanning (default setup is free for public repositories), and private vulnerability
  reporting; publish a SECURITY.md.
- Sign commits and tags (SSH or GPG) so they show as Verified.
- Protect the account: 2FA, fine-grained personal access tokens with expiry and minimal scope.

## 10. Configuration and deployment hardening

- Production runs with debug off, stack traces hidden, sample and admin endpoints removed or
  protected (for Spring Boot Actuator, expose only `health` and `info` publicly).
- Containers run as non-root on minimal base images, with read-only file systems where possible,
  dropped capabilities and no secrets in layers.
- Cloud: least-privilege IAM, no public storage unless intended, encryption at rest, tight network
  rules, audit logging enabled.
- Rate limits and request size limits on public endpoints.
- Runtimes and dependencies are patched on a schedule, not only after incidents.

## 11. Building features on LLMs

- Treat model output as untrusted input: never execute it, never render it as raw HTML, never
  splice it into SQL or shell commands.
- Content from users, documents, email and the web can carry instructions (prompt injection).
  Keep instructions separate from data, give agents least-privilege tools, require human
  confirmation for consequential actions, and keep secrets out of prompts.
- See the OWASP Top 10 for LLM Applications.

## 12. Threat modelling in four questions

For any new feature that handles data or crosses a trust boundary, answer briefly (in the PR or
an ADR):

1. What are we building? (data flows, trust boundaries, assets)
2. What can go wrong? (STRIDE: spoofing, tampering, repudiation, information disclosure, denial
   of service, elevation of privilege)
3. What are we going to do about it?
4. Did we do a good job? (abuse-case tests, review)

## 13. Security review checklist for a diff

- [ ] Every new input is validated at the boundary
- [ ] All SQL is parameterised; identifiers come from allowlists
- [ ] No input reaches a shell, a file path, `eval`, a template engine or a deserialiser unchecked
- [ ] Output is encoded for its context; no unsafe HTML sinks
- [ ] Every new endpoint or operation checks authorisation server-side, per object
- [ ] No secrets in code, config, tests, logs or history; new config documented in `.env.example`
- [ ] Errors fail closed and reveal nothing internal; logs carry no secrets or personal data and
      neutralise CR/LF
- [ ] Crypto uses vetted libraries, current algorithms and a CSPRNG
- [ ] New dependencies verified (existence, maintenance, licence, vulnerabilities) and locked
- [ ] Workflow changes keep least-privilege permissions, SHA-pinned actions, no untrusted
      interpolation
- [ ] Limits exist for sizes, rates and timeouts on anything externally reachable

## 14. Tools

| Purpose | Tools |
| --- | --- |
| Static analysis (SAST) | CodeQL, Semgrep, SpotBugs with FindSecBugs, Ruff `S` rules or Bandit, eslint-plugin-security |
| Secrets | gitleaks, TruffleHog, GitHub secret scanning and push protection |
| Dependencies (SCA) | Dependabot, Renovate, OWASP Dependency-Check, pip-audit, npm audit, osv-scanner |
| Containers and IaC | Trivy, Grype, hadolint, Checkov |
| Dynamic testing (DAST) | OWASP ZAP |
| CI workflows | actionlint, zizmor |
| Repository posture | OpenSSF Scorecard |
