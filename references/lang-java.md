# Java

Java rewards explicitness: clear types, immutable data, small classes and honest exceptions.
Independent 2026 testing found Java the weakest language for the security of AI-generated code,
so pair this file with references/security.md on any Java change that touches input, SQL or logs.

## Contents

1. Versions and build
2. Style and static analysis
3. Modern Java to use
4. Things to avoid
5. Null handling
6. Exceptions
7. JDBC and data access
8. Logging
9. Testing
10. Spring Boot notes
11. Project layout
12. Checklist

---

## 1. Versions and build

- New projects target the current LTS release, Java 25 (September 2025), unless the course,
  organisation or project pins another; Java 21 is also LTS. The next LTS is planned for
  September 2027 (Java 29). Use non-LTS releases only for short-lived experiments.
- Set the language level with `maven.compiler.release` (or `<release>` in the compiler plugin),
  not `source`/`target`, so the code compiles against the right platform API.
- Commit the build wrapper (`mvnw` and `.mvn/wrapper/`, or `gradlew` and `gradle/wrapper/`). CI
  and documentation use the wrapper: `./mvnw -B -ntp verify`.
- Pin every dependency and plugin version. No version ranges, no SNAPSHOTs in releases. Manage
  families with BOMs (`junit-bom`, the Testcontainers BOM, Spring Boot's dependency management).
- Use `maven-enforcer-plugin` to require the Java and Maven versions.
- Run unit tests with Surefire and integration tests (`*IT.java`) with Failsafe; report coverage
  with JaCoCo.

## 2. Style and static analysis

- Follow the project's established style. For a new project, enforce google-java-format through
  Spotless (`spotless:check` in CI, `spotless:apply` locally) in its AOSP mode: 4-space
  indentation and 100-column lines, matching most Java codebases and IDE defaults (and the
  examples in this skill). Plain Google style (2-space) is equally fine if chosen deliberately.
- Static analysis, adopted gradually and failing CI on new findings:
  - Error Prone: compile-time bug patterns;
  - SpotBugs with FindSecBugs: bug and security patterns in bytecode;
  - PMD: smells and complexity;
  - Checkstyle: conventions, if the organisation has a config.
- Null safety: JSpecify annotations (`@NullMarked` on packages, `@Nullable` where null is allowed),
  checked by NullAway.
- Packages are lowercase, reverse-domain, without underscores
  (`com.example.brightpath.students`). Constants are `static final` and immutable, in
  `UPPER_SNAKE_CASE`. One top-level class per file. No wildcard imports; static imports only for
  test assertions and well-known constants.

## 3. Modern Java to use

**Records** for immutable data: DTOs, value objects, query results. Validate in the compact
constructor.

```java
public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");
        if (end.isBefore(start)) {
            throw new IllegalArgumentException("end " + end + " is before start " + start);
        }
    }

    public boolean contains(LocalDate date) {
        return !date.isBefore(start) && !date.isAfter(end);
    }
}
```

**Sealed types with pattern-matching `switch`** (Java 21+) for closed sets of variants. The switch
is exhaustive, so adding a variant becomes a compile error everywhere it must be handled.

```java
public sealed interface PaymentResult permits Paid, Declined, Pending {}
public record Paid(String receiptId) implements PaymentResult {}
public record Declined(String reason) implements PaymentResult {}
public record Pending(Instant retryAt) implements PaymentResult {}

static String describe(PaymentResult result) {
    return switch (result) {
        case Paid paid -> "Paid, receipt " + paid.receiptId();
        case Declined declined -> "Declined: " + declined.reason();
        case Pending pending -> "Pending until " + pending.retryAt();
    };
}
```

Also:

- **Enums with behaviour** instead of int or string constants (`Role.ADMIN`, not
  `USER_ADMIN_ROLE = 1`).
- **`var`** only when the type is obvious from the right-hand side.
- **Text blocks** for multi-line SQL and JSON.
- **Switch expressions** with arrows; `instanceof` and record patterns.
- **Immutable collections**: `List.of`, `Map.of`, `Stream.toList()`, `List.copyOf` for defensive
  copies.
- **`java.time`** for all dates and times.
- **Streams** when they read better than a loop: no side effects inside `map` or `filter`; extract
  a method when a chain grows past a handful of steps.
- **`Optional`** only as a return type for a possibly absent single result. Never as a field,
  parameter or collection element. Never call `get()` unchecked; use `orElseThrow(...)`, `map`,
  `orElse`.
- **Virtual threads** (Java 21+) for high-concurrency blocking I/O
  (`Executors.newVirtualThreadPerTaskExecutor()`); limit concurrency with semaphores or
  connection pools, not by pooling threads.
- **`java.net.http.HttpClient`** with connect and request timeouts.

## 4. Things to avoid

- `java.util.Date`, `Calendar`, `SimpleDateFormat`.
- Legacy collections (`Vector`, `Hashtable`, `Stack`): use `ArrayList`, `HashMap`, `ArrayDeque`.
- Raw types and unexplained unchecked casts.
- `==` to compare strings or boxed numbers.
- `float` and `double` for money.
- Public mutable fields, setters by default, returning internal mutable collections.
- Field injection (`@Autowired` on fields): use constructor injection.
- `System.out`, `System.err` and `printStackTrace()` in production code.
- `catch (Exception)` or `catch (Throwable)` outside boundary handlers; `throws Exception`.
- Mutable static state and hand-rolled singletons.
- `finalize()`; Java native serialisation of untrusted data.
- `toLowerCase()` or `toUpperCase()` without `Locale.ROOT` for identifiers and keys.
- Introducing Lombok in a codebase that doesn't use it; records cover most needs. Follow it where
  the codebase already does.
- Abstract classes with a single subclass; deep inheritance hierarchies.

## 5. Null handling

- Non-null by default; mark exceptions explicitly with `@Nullable`.
- Check arguments at boundaries with `Objects.requireNonNull(value, "value")`.
- Return empty collections, and `Optional` for an absent single result; public APIs never return
  `null` unless it is documented and annotated.
- From `ResultSet`, read nullable columns with `getObject(column, Integer.class)` (returns `null`
  for SQL `NULL`); primitive getters such as `getInt` return `0`, so check `wasNull()` if you
  use them.

## 6. Exceptions

references/errors-and-logging.md applies in full; the AmaliTech lab rules come from the Java
edition of the coding standards and apply literally. Java specifics:

- Domain exceptions extend `RuntimeException` (or a small project base type that callers actually
  catch) and carry structured fields.
- Translate `SQLException` and `IOException` at the infrastructure boundary, keeping the cause.
- Restore the interrupt flag on `InterruptedException`.
- Every `AutoCloseable` goes in try-with-resources.

## 7. JDBC and data access

- Obtain connections from an injected `DataSource` backed by a pool (HikariCP). Read the URL,
  user and password from the environment; never hard-code credentials.
- One repository interface per aggregate (`StudentRepository`) with a JDBC implementation
  (`JdbcStudentRepository`). SQL lives in `private static final` text blocks with explicit
  column lists. No SQL in controllers, services or `main`.
- Always `PreparedStatement` with `?` placeholders and typed setters (`setLong`,
  `setObject(i, localDate)`, `setNull(i, Types.BIGINT)`). Never concatenate values into SQL.
- try-with-resources for `Connection`, `PreparedStatement` and `ResultSet`.
- Map rows in one place (a private `mapX(ResultSet)` method or a row-mapper class) into records.
- Inserts: use PostgreSQL's `RETURNING id`, or `prepareStatement(sql,
  Statement.RETURN_GENERATED_KEYS)`.
- Transactions across several statements: `setAutoCommit(false)`, `commit()` on success,
  `rollback()` on failure (then rethrow with context), and restore auto-commit before the pooled
  connection is returned. Wrap this in one small helper instead of repeating it.
- Set `setQueryTimeout(seconds)`; batch bulk inserts with `addBatch()`/`executeBatch()`.
- Turn database errors into meaningful exceptions using PostgreSQL SQLSTATE codes: `23505` unique
  violation (`DuplicateEmailException`), `23503` foreign-key violation, `40001` serialisation
  failure (safe to retry).
- Map `timestamptz` to `OffsetDateTime` and `date` to `LocalDate` with `getObject`/`setObject`.
- Test repositories against real PostgreSQL with Testcontainers, applying the same migrations as
  production.

```java
public final class JdbcStudentRepository implements StudentRepository {
    private static final String FIND_BY_EMAIL_SQL = """
            SELECT id, full_name, email, created_at
              FROM student
             WHERE email = ?
            """;

    private final DataSource dataSource;

    public JdbcStudentRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public Optional<Student> findByEmail(EmailAddress email) {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(FIND_BY_EMAIL_SQL)) {
            statement.setString(1, email.value());
            try (ResultSet resultSet = statement.executeQuery()) {
                return resultSet.next() ? Optional.of(mapStudent(resultSet)) : Optional.empty();
            }
        } catch (SQLException e) {
            // No email in the message: it is personal data and would end up in logs.
            throw new RepositoryException("Failed to look up student by email", e);
        }
    }

    private static Student mapStudent(ResultSet resultSet) throws SQLException {
        return new Student(
                resultSet.getLong("id"),
                resultSet.getString("full_name"),
                new EmailAddress(resultSet.getString("email")),
                resultSet.getObject("created_at", OffsetDateTime.class));
    }
}
```

## 8. Logging

- SLF4J API with Logback or Log4j2:
  `private static final Logger log = LoggerFactory.getLogger(EnrollmentService.class);`
- Parameterised messages with the exception last; MDC for correlation ids; JSON output in
  services (for example logstash-logback-encoder).

## 9. Testing

- JUnit 6 (Jupiter API, Java 17+ baseline) through `junit-bom`; AssertJ assertions; Mockito
  sparingly; Testcontainers (`postgresql` module) for repositories; Awaitility for asynchronous
  conditions.
- `@DisplayName` sentences or `method_condition_result` names; `@Nested` classes to group
  scenarios; `@ParameterizedTest` for tables of cases; `@TempDir` for files.
- ArchUnit can enforce architecture rules (for example "controllers never use repositories
  directly").

## 10. Spring Boot notes

- Constructor injection with `final` fields (a single constructor needs no `@Autowired`).
- Configuration through `@ConfigurationProperties` records with `@Validated`, not scattered
  `@Value` annotations.
- Thin controllers; request DTOs validated with `@Valid`; one `@RestControllerAdvice` that
  returns `ProblemDetail` responses.
- `@Transactional` on public application-service methods (read-only for queries); remember that
  self-invocation bypasses the proxy.
- Watch for N+1 queries with Spring Data; never expose entities directly in the API.
- Profiles hold environment differences; no `if (prod)` code.
- Expose only `health` and `info` Actuator endpoints publicly.
- Flyway for migrations; test slices (`@WebMvcTest`, `@DataJdbcTest`) with Testcontainers.

## 11. Project layout

Package by feature:

```text
src/main/java/com/example/brightpath/
    students/   Student.java, StudentRepository.java, JdbcStudentRepository.java, StudentService.java
    sessions/   ...
    billing/    ...
    shared/     only types genuinely shared across features
src/main/resources/db/migration/   V1__create_student_table.sql, ...
src/test/java/com/example/brightpath/students/   mirrors main
```

## 12. Checklist

- [ ] Builds with the wrapper on the pinned Java release; dependency and plugin versions pinned
- [ ] Formatter and static analysis clean
- [ ] Records, enums and sealed types used where they model the domain better than classes and
      constants
- [ ] No `Date`/`Calendar`, no floating-point money, no raw types, no field injection
- [ ] Nulls handled deliberately; `Optional` only as a return type
- [ ] All SQL parameterised and in repositories; resources in try-with-resources; `SQLException`
      translated with context and cause
- [ ] SLF4J logging, parameterised, nothing sensitive
- [ ] JUnit 6 tests, with Testcontainers for database code
