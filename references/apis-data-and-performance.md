# APIs, data access and performance

Backend code earns trust by being predictable: APIs that behave the way HTTP says they should,
data that stays consistent under concurrency, and performance that holds up under real load.

## Contents

1. HTTP API design
2. Evolving an API without breaking clients
3. Data access patterns
4. Transactions and consistency
5. Concurrency
6. Performance
7. Caching
8. Configuration
9. Time, money, text and identifiers
10. Checklist

---

## 1. HTTP API design

- **Resources are plural nouns**: `/students`, `/students/{studentId}`,
  `/sessions/{sessionId}/enrollments`. Model non-CRUD actions as sub-resources where possible
  (`POST /invoices/{invoiceId}/payments`, `POST /sessions/{sessionId}/cancellation`).
- **Methods keep their HTTP meaning**: `GET` is safe and idempotent; `POST` creates or performs a
  non-idempotent action; `PUT` replaces and is idempotent; `PATCH` partially updates (JSON Merge
  Patch or JSON Patch); `DELETE` is idempotent.
- **Status codes**: `200` OK, `201` Created with a `Location` header, `202` Accepted for
  asynchronous work (plus a status resource), `204` No Content, then the error codes listed in
  references/errors-and-logging.md section 8, and `412` when an `If-Match` precondition fails.
- **Payloads**: JSON with one field-naming style across the API (`camelCase` by default);
  timestamps in ISO 8601 with an offset, normally UTC (`2026-03-01T09:00:00Z`); enums as strings;
  empty arrays instead of `null` for collections; identifiers as strings if they could exceed
  JavaScript's safe integer range.
- **Pagination**: cursor-based (`?limit=50&cursor=...` returning `nextCursor`) for large or
  changing collections; offset pagination is acceptable for small admin lists; always cap `limit`.
- **Filtering and sorting** use allowlisted fields: `?status=active&sort=-createdAt`.
- **Idempotency**: accept an `Idempotency-Key` header on POSTs that create payments, orders or
  anything that must not happen twice, so clients can retry safely.
- **Optimistic concurrency**: return an `ETag`, require `If-Match` on updates, answer `412` on a
  mismatch.
- **Errors**: Problem Details (RFC 9457).
- **Security**: authenticate every non-public endpoint, authorise per object, rate-limit, cap
  request sizes, configure CORS narrowly (see references/security.md).
- **Contract**: keep an OpenAPI description in the repository, generated from code or written
  first, validated in CI, with examples.
- **Health**: separate liveness and readiness endpoints.

## 2. Evolving an API without breaking clients

- Additive changes are safe: new endpoints, new optional request fields, new response fields.
- Breaking changes: removing or renaming fields, changing types or meaning, adding required
  inputs, changing status codes or error formats, tightening validation on existing fields.
- Version the major contract in the path (`/api/v1`); create `v2` only for breaking changes and
  run both during the migration window. Announce removal with `Deprecation` and `Sunset` headers
  and in the changelog.
- Clients are tolerant readers: they ignore fields they don't know.
- Libraries follow SemVer: deprecate in a minor release, remove in the next major.

## 3. Data access patterns

- One repository (or DAO) per aggregate, behind an interface the application layer owns. SQL
  lives only there. Repositories return domain objects or records, never `ResultSet`s,
  connections or driver types.
- Parameterised queries with explicit column lists; map `NULL`s deliberately.
- **No N+1 queries**: load related rows with a join or a batched `IN (...)` query; watch ORM lazy
  loading; on hot paths, assert the number of queries in tests.
- Paginate in the query. Never load a whole table into memory.
- Use a connection pool (HikariCP for JDBC) sized modestly; set connection, statement and
  transaction timeouts; close everything (try-with-resources).
- Batch bulk writes (JDBC batches, PostgreSQL `COPY`).
- Schema changes go through versioned migrations (references/lang-sql-postgresql.md).

## 4. Transactions and consistency

- A transaction spans one use case, at the application-service layer, and stays short. No remote
  calls (HTTP, email, queues) inside a database transaction.
- Choose isolation deliberately. PostgreSQL defaults to READ COMMITTED; invariants spanning several
  rows need `SERIALIZABLE` (with retry on serialisation failure) or explicit locking.
- **Check-then-act is a race.** "Count enrollments, then insert if below capacity" lets two requests
  both pass the check. Make the operation atomic instead:

  ```sql
  UPDATE tutoring_session
     SET enrolled_count = enrolled_count + 1
   WHERE id = ? AND enrolled_count < capacity;
  -- 0 rows updated means the session was full: raise SessionFullException
  ```

  or lock the row (`SELECT ... FOR UPDATE`) for a short critical section.
- Use optimistic locking (a `version` column) for records users edit.
- Enforce invariants in the database too (`UNIQUE`, `CHECK`, foreign keys); it is the last line
  of defence against races and bugs.
- To publish an event reliably together with a database change, use the transactional outbox
  pattern. Make message consumers idempotent, because delivery is usually at least once.

## 5. Concurrency

- Prefer immutable data and message passing; minimise shared mutable state; confine state to one
  thread or task where possible.
- Use high-level tools: executors, `CompletableFuture` or virtual threads (Java 21+) for blocking
  I/O, `asyncio.TaskGroup` in Python, worker pools in Node. No hand-managed threads in application
  code.
- Use thread-safe collections and atomics; document each class's thread-safety.
- Don't hold locks while doing I/O; acquire multiple locks in a consistent order; use timeouts.
- Bound queues and pools and apply backpressure.
- Stress-test concurrency-sensitive code paths.

## 6. Performance

- Correct and clear first, then optimise what measurement shows matters: profilers (JFR or
  async-profiler, py-spy, Node's profiler), `EXPLAIN (ANALYZE, BUFFERS)` for SQL, load tests (k6,
  Gatling), JMH for Java micro-benchmarks.
- Never be negligent, even without a profiler:
  - no nested loops over large collections where a map or set lookup works;
  - no N+1 queries, unbounded result sets or whole-table loads;
  - no string concatenation inside large loops (use a builder);
  - no re-compiling the same regular expression in a loop;
  - batch chatty network calls; run independent I/O concurrently;
  - add indexes for the queries you actually run.
- Define latency budgets (for example p95) for key endpoints when performance is a requirement.

## 7. Caching

- Cache only with a clear invalidation rule and a TTL. The key includes everything the value
  depends on (user, tenant, locale, version).
- Never put user-specific data in a shared cache without the user in the key.
- Use HTTP caching correctly (`Cache-Control`, `ETag`).
- Measure the hit rate and guard against stampedes on expiry.

## 8. Configuration

- Configuration comes from the environment; the same build artefact runs in every environment.
- Load configuration into a typed object and validate it at startup; fail fast if something
  required is missing.
- No `if (environment == "prod")` branches in business code; express differences as configuration.
- Use feature flags for unfinished or risky features, and delete them once fully rolled out.
- Document every setting in the README and `.env.example`.

## 9. Time, money, text and identifiers

- **Time**: store instants in UTC (`timestamptz`, `Instant` or `OffsetDateTime`); convert to the
  user's zone at the edges using IANA zone ids (`Africa/Accra`); use date-only types for dates
  (`LocalDate`, `date`). Never `java.util.Date` or `Calendar`. Inject a `Clock`.
- **Money**: integer minor units plus an ISO 4217 currency code (`GHS`, `USD`), or `BigDecimal`
  with explicit scale and rounding mode. Never `float` or `double`. In PostgreSQL, `numeric` or
  `bigint` minor units.
- **Text**: UTF-8 everywhere (source files, database encoding, HTTP `charset`). Normalise Unicode
  (NFC) before comparing user-entered text when it matters. Lowercase identifiers with
  `Locale.ROOT` in Java to avoid locale surprises such as the Turkish dotless i.
- **Identifiers**: don't expose sequential database ids where enumeration matters; use UUIDs
  (time-ordered UUIDv7 keeps indexes compact) or other opaque public ids.

## 10. Checklist

- [ ] Resource names, methods and status codes follow HTTP semantics
- [ ] Errors use Problem Details; payload conventions are consistent across the API
- [ ] Lists paginate with a capped limit; filters and sorts are allowlisted
- [ ] No breaking change without a new version and a deprecation path
- [ ] SQL confined to repositories, parameterised, free of N+1 patterns, paginated
- [ ] Transactions are short, contain no remote calls, and protect invariants atomically
- [ ] Shared mutable state minimised; races handled by atomic operations or constraints
- [ ] Performance claims backed by measurement; no obviously quadratic or unbounded work
- [ ] Configuration typed, validated at startup, documented
- [ ] Time in UTC, money exact, text UTF-8
