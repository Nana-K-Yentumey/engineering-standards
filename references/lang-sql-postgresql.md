# SQL and PostgreSQL

The database outlives every application written against it. Design it so the data stays correct
even when application code has bugs or runs concurrently.

## Contents

1. Schema design
2. Naming
3. Choosing types
4. Constraints and integrity
5. Indexes
6. Migrations
7. Writing queries
8. Transactions, locking and concurrency
9. Security
10. Diagnosing performance
11. Formatting and tooling
12. Checklist

---

## 1. Schema design

- Model the domain. Normalise to third normal form by default; denormalise only for a measured
  reason, documented, with a plan for keeping copies consistent.
- One table per entity. Many-to-many relationships get a junction table that can carry its own
  attributes (`enrollment(student_id, session_id, enrolled_at, status)`).
- Surrogate primary keys: `bigint GENERATED ALWAYS AS IDENTITY` (the standard replacement for
  `serial`), or `uuid` (preferably time-ordered UUIDv7) when ids are public or generated outside
  the database. Enforce natural keys with `UNIQUE` constraints.
- Every table has a primary key and `created_at timestamptz NOT NULL DEFAULT now()`; tables whose
  rows change also get `updated_at`.
- Soft deletes only when the requirement demands them: every query then has to remember the
  filter. An archive table is often simpler.
- No entity-attribute-value designs. `jsonb` is fine for genuinely schemaless payloads, not for
  core relational data.

## 2. Naming

- Lowercase `snake_case` for everything. Never quoted mixed-case identifiers (`"StudentName"`
  must then be quoted forever).
- Tables: singular (`student`, `tutoring_session`) or plural, applied consistently. Default to
  singular; follow the existing schema.
- Primary key column `id`; foreign keys `<referenced_table>_id` (`student_id`); booleans
  `is_`/`has_` (`is_active`); instants `<verb>_at` (`created_at`, `cancelled_at`); dates
  `<noun>_date` (`birth_date`).
- Avoid reserved words: `user`, `order`, `group` become `app_user`, `purchase_order`,
  `study_group`.
- Name constraints and indexes explicitly so errors and migrations are readable:
  `pk_student`, `fk_enrollment_student`, `uq_student_email`, `ck_tutoring_session_capacity`,
  `ix_enrollment_session_id`.
- Flyway migrations: `V<version>__<description>.sql` with two underscores, for example
  `V3__add_capacity_to_tutoring_session.sql`; repeatable scripts (views, functions) as
  `R__<name>.sql`.

## 3. Choosing types

| Data | Type | Avoid |
| --- | --- | --- |
| Text | `text`, plus a `CHECK` on length if a real limit exists | `char(n)`; `varchar(n)` with an arbitrary limit |
| Identifiers, growing counts | `bigint` | `integer` for anything that can grow large |
| Money, exact decimals | `numeric(p, s)` or `bigint` minor units | `real`, `double precision`, the locale-dependent `money` type |
| Points in time | `timestamptz` | `timestamp` without time zone for events |
| Calendar dates | `date` | Strings |
| Durations | `interval` | Integers without units |
| Flags | `boolean NOT NULL DEFAULT ...` | Nullable booleans |
| UUIDs | `uuid` | `text` |
| Small, closed sets of values | `text` with a `CHECK (status IN (...))`, or a lookup table | PostgreSQL `ENUM` types unless the set will never shrink or be renamed |
| Semi-structured data | `jsonb`, with a GIN index if queried | `json` |
| Case-insensitive unique text | A unique index on `lower(email)`, or `citext` | Relying on the application to lowercase |

## 4. Constraints and integrity

- `NOT NULL` by default; allow `NULL` only when absence means something.
- Foreign keys always, with a deliberate `ON DELETE` (the default `NO ACTION` or `RESTRICT` for
  most; `CASCADE` only for rows that cannot exist without their parent).
- `UNIQUE` for natural keys: `uq_student_email`, `uq_enrollment_student_session`.
- `CHECK` for domain rules: `capacity > 0`, `end_time > start_time`,
  `enrolled_count BETWEEN 0 AND capacity`.
- Exclusion constraints prevent overlaps, such as a tutor being double-booked:

  ```sql
  CREATE EXTENSION IF NOT EXISTS btree_gist;

  ALTER TABLE tutoring_session
      ADD CONSTRAINT ex_tutoring_session_tutor_overlap
      EXCLUDE USING gist (tutor_id WITH =, tstzrange(start_time, end_time) WITH &&);
  ```

- Application validation gives friendly messages; database constraints guarantee integrity under
  concurrency and bugs. Have both.

## 5. Indexes

- Primary keys and unique constraints get indexes automatically. **Foreign keys don't**: index FK
  columns used in joins, filters or cascading deletes.
- Index the queries you actually run (`WHERE`, `JOIN`, `ORDER BY`). In a composite index put
  equality columns first, then range or sort columns.
- Use partial indexes for hot subsets (`WHERE is_active`), expression indexes (`lower(email)`),
  and covering indexes (`INCLUDE (...)`) where they pay.
- Don't over-index write-heavy tables; find unused indexes in `pg_stat_user_indexes`.
- On large live tables use `CREATE INDEX CONCURRENTLY`, which cannot run inside a transaction
  block; configure the migration tool to run that script outside one.
- Prove the index is used with `EXPLAIN (ANALYZE, BUFFERS)`.

## 6. Migrations

- Every schema change is a versioned migration (Flyway or Liquibase), committed with the code that
  needs it and reviewed like code.
- **Never edit or delete a migration that has run anywhere shared.** Write a new one; editing
  breaks checksums and makes environments diverge.
- One concern per migration. Reference or seed data separate from schema changes; test data never
  in production migrations.
- Zero-downtime changes follow expand, migrate, contract: add the new column or table; deploy code
  that writes both; backfill in batches; switch reads; drop the old structure in a later release.
  Never rename or drop something running code still uses in the same deployment.
- Know which operations lock or rewrite big tables (changing a column type, adding `NOT NULL` to a
  populated column without a safe default, building an index without `CONCURRENTLY`) and set a
  `lock_timeout` in migrations.
- Test migrations from an empty database in CI (Testcontainers) and against production-like data
  before risky releases. Plan roll-forward fixes and keep tested backups; don't count on undo
  scripts.

## 7. Writing queries

- Explicit column lists; no `SELECT *` in application code.
- Parameters always: values are bound, never concatenated (references/security.md section 3).
- Explicit `JOIN ... ON`, short meaningful aliases.
- Keep predicates index-friendly: don't wrap an indexed column in a function unless an expression
  index matches it.
- Deterministic order: `ORDER BY` whenever order matters, with a unique tiebreaker such as `id`.
- Keyset pagination for large or deep lists:

  ```sql
  SELECT id, full_name, created_at
    FROM student
   WHERE (created_at, id) < (?, ?)
   ORDER BY created_at DESC, id DESC
   LIMIT ?;
  ```

- `NULL` logic: `= NULL` is never true; use `IS NULL` and `IS DISTINCT FROM`. `NOT IN` with a
  `NULL` in the list returns nothing; use `NOT EXISTS`.
- Use CTEs for readability (PostgreSQL inlines them unless marked `MATERIALIZED`).
- Upsert with `INSERT ... ON CONFLICT (...) DO UPDATE` or `DO NOTHING`; save round trips with
  `RETURNING`.
- Bulk loads with `COPY` or batched multi-row inserts.

## 8. Transactions, locking and concurrency

- PostgreSQL defaults to READ COMMITTED. For check-then-act logic, use a conditional `UPDATE`
  checked by affected row count, or `SELECT ... FOR UPDATE`; for invariants across many rows use
  `SERIALIZABLE` and retry on SQLSTATE `40001`.
- Keep transactions short; never hold one open across user input or network calls.
- Set `statement_timeout` and `lock_timeout` so a stuck query fails instead of piling up.
- Avoid deadlocks by touching rows in a consistent order; retry on `40P01` (deadlock detected).

## 9. Security

- The application connects as a least-privilege role: data access only, no DDL, never a superuser.
  Migrations run as a separate role that owns the schema.
- Credentials come from the environment or a secret manager; remote connections use TLS with
  certificate verification (`sslmode=verify-full`).
- Dynamic SQL inside PL/pgSQL uses `format()` with `%I` and `%L`, or `EXECUTE ... USING`, never
  concatenation.
- Consider row-level security for multi-tenant tables.
- Passwords are hashed by the application (Argon2id or bcrypt), never stored reversibly.
- Backups are restored regularly to prove they work.

## 10. Diagnosing performance

- `EXPLAIN (ANALYZE, BUFFERS)` against realistic data volumes. Look for sequential scans over
  large tables, estimates far from actual row counts (run `ANALYZE`), nested loops over large
  inputs, and sorts spilling to disk.
- `pg_stat_statements` shows the most expensive queries in a running system.
- Watch autovacuum and table bloat on busy tables.
- Pool connections in the application (HikariCP); add PgBouncer when there are many clients.

## 11. Formatting and tooling

- Keywords uppercase, identifiers lowercase, one clause per line, consistent indentation.
- Lint and format with `sqlfluff` (dialect `postgres`) or `pg_format`.

```sql
SELECT s.id,
       s.full_name,
       COUNT(e.id) AS enrollment_count
  FROM student AS s
  LEFT JOIN enrollment AS e
         ON e.student_id = s.id
        AND e.status = 'active'
 WHERE s.is_active
 GROUP BY s.id, s.full_name
 ORDER BY enrollment_count DESC, s.id;
```

## 12. Checklist

- [ ] Every table has a primary key, `NOT NULL` where possible, foreign keys, and `CHECK` or
      `UNIQUE` constraints for its rules
- [ ] Types chosen per section 3 (`timestamptz`, exact numerics, `text`)
- [ ] Consistent `snake_case` names; constraints and indexes named explicitly
- [ ] Foreign-key and query-pattern indexes exist and are proven with `EXPLAIN`
- [ ] Changes ship as new, versioned migrations; applied migrations untouched; risky operations
      planned for zero downtime
- [ ] Queries parameterised, explicit columns, deterministic order, keyset pagination where large
- [ ] Concurrency-sensitive rules enforced atomically in the database
- [ ] Least-privilege roles; credentials outside the repository
