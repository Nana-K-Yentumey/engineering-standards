# Naming and readability

Names are the main documentation most code will ever get. A reader should understand what a
thing is for, without opening its definition, from its name and the names around it.

## Contents

1. Universal naming rules
2. Casing by language and artefact
3. Naming patterns by kind
4. Words to avoid and what to use instead
5. Formatting
6. Comments and doc comments
7. Readability techniques
8. A worked before-and-after

---

## 1. Universal naming rules

1. **Reveal intent.** Say what the thing means in the domain, not how it is stored:
   `overdueInvoices`, not `list1`; `maxLoginAttempts`, not `n`.
2. **Use the domain's vocabulary.** If the business says "session", "tutor" and "enrolment",
   the code says `Session`, `Tutor`, `Enrollment`. Don't invent synonyms.
3. **One word per concept, one concept per word.** Pick `find` *or* `fetch` *or* `retrieve` for
   lookups and use it everywhere. Don't use `add` to mean both "insert" and "sum".
4. **Pick one spelling variant.** Identifiers normally use American English, as most libraries
   do (`color`, `initialize`, `enroll`), even when prose in docs uses British English. Never mix
   `enrol` and `enroll` in identifiers within one codebase; follow whatever it already uses.
5. **Make length proportional to scope.** `i` is fine in a three-line loop; a field used across a
   class needs a full name; a public API name must be unambiguous out of context.
6. **Searchable and pronounceable.** `genYmdHms` fails both; `generationTimestamp` passes.
7. **No encodings.** No Hungarian notation (`strName`), no member prefixes (`m_name`), no type
   suffixes (`nameString`, `studentList`), no `I` prefix on interfaces except in C# where it is
   the convention.
8. **Don't mislead.** `accountList` must be a list. `getTotal()` must be cheap; if it hits the
   database or network, call it `loadTotal()` or `fetchTotal()`. `isValid()` must not mutate.
9. **Distinguish meaningfully.** `student1`/`student2`, `data`/`dataInfo`, `process`/`doProcess`
   tell the reader nothing. Name the difference: `sourceStudent`/`targetStudent`.
10. **Units and meaning in numbers.** `timeoutMs`, `retryDelaySeconds`, `amountInMinorUnits`
    (cents, pesewas), `pageSize`, `maxAttempts`, or better, a type that carries the unit
    (`Duration`, `Money`).
11. **Positive booleans.** `hasCapacity` reads better than `isNotFull`; `!isEnabled` reads
    better than `isDisabled == false`.

## 2. Casing by language and artefact

Follow the language's official style guide exactly; when a codebase deviates consistently,
follow the codebase.

| Artefact | Java / Kotlin | Python | TypeScript / JS | C# | Go |
| --- | --- | --- | --- | --- | --- |
| Class, interface, type, enum | `PascalCase` | `PascalCase` | `PascalCase` | `PascalCase` (`IThing` interfaces) | `PascalCase` exported, `camelCase` unexported |
| Method, function | `camelCase` | `snake_case` | `camelCase` | `PascalCase` | `MixedCaps` |
| Variable, parameter | `camelCase` | `snake_case` | `camelCase` | `camelCase` | `camelCase` |
| Constant | `UPPER_SNAKE_CASE` (`static final`) | `UPPER_SNAKE_CASE` (module level) | `UPPER_SNAKE_CASE` for module-level true constants, else `camelCase` | `PascalCase` | `MixedCaps` |
| Enum constant | `UPPER_SNAKE_CASE` | `UPPER_SNAKE_CASE` | `PascalCase` members (or follow the codebase) | `PascalCase` | `MixedCaps` |
| Private member | no prefix | `_leading_underscore` | `#field` or no prefix | `_camelCase` | lowercase first letter |
| Package / module | `com.org.app.feature` (lowercase, no underscores) | `snake_case` modules, short lowercase packages | file names in `kebab-case` or per framework | `PascalCase` namespaces | short lowercase single word |
| Source file | `ClassName.java` | `module_name.py` | `kebab-case.ts`, `PascalCase.tsx` for components (per framework) | `ClassName.cs` | `lowercase_words.go` |
| Test file | `ClassNameTest.java`, `ClassNameIT.java` | `test_module_name.py` | `name.test.ts` or `name.spec.ts` | `ClassNameTests.cs` | `name_test.go` |

Other artefacts:

| Artefact | Convention | Example |
| --- | --- | --- |
| SQL tables, columns, schemas | lowercase `snake_case`, never quoted mixed case | `tutoring_session.start_time` |
| SQL keys and indexes | prefixed by kind | `pk_student`, `fk_enrollment_student`, `uq_student_email`, `ix_enrollment_session_id` |
| REST paths | lowercase, plural nouns, `kebab-case` | `/api/v1/tutoring-sessions/{sessionId}/enrollments` |
| JSON fields | one style across the whole API (`camelCase` is the common default) | `"startTime": "2026-03-01T09:00:00Z"` |
| Environment variables | `UPPER_SNAKE_CASE` with an app prefix | `BRIGHTPATH_DB_URL` |
| CLI flags | `--kebab-case` | `--dry-run` |
| Git branches | `type/issue-kebab-summary` | `fix/57-null-tutor-email` |
| Docker images | lowercase | `ghcr.io/org/bright-path-api:1.4.2` |
| Terraform resources and variables | `snake_case` | `aws_s3_bucket.report_archive` |
| Kubernetes objects | lowercase `kebab-case` (DNS-1123) | `bright-path-api` |
| CSS classes | `kebab-case` (BEM if the project uses it) | `session-card__title--active` |
| Shell variables | lowercase locals, `UPPER_CASE` for exported or readonly constants | `local retry_count`, `readonly MAX_RETRIES=3` |

## 3. Naming patterns by kind

**Classes and types** are nouns or noun phrases. Use role suffixes only when they carry meaning:
`StudentRepository` (persistence), `EnrollmentService` (application use cases),
`EnrollmentController` (HTTP), `StudentMapper`, `ScheduleValidator`, `SessionFactory`,
`SessionFullException`, `DatabaseProperties`. Name an implementation by what makes it
different: `JdbcStudentRepository implements StudentRepository`, not `StudentRepositoryImpl`
(use `Impl` only where a framework convention requires it).

**Methods and functions** are verb phrases. Keep a consistent verb vocabulary:

| Verb | Meaning |
| --- | --- |
| `get` | Cheap accessor, or lookup that must succeed (throws if missing) |
| `find` | Lookup that may come back empty (`Optional`, `None`, `undefined`) |
| `list` / `findAll` | Returns a collection (possibly empty, never null) |
| `create`, `update`, `delete` | Persistence operations; use one set consistently |
| `is`, `has`, `can`, `should` | Returns a boolean, no side effects |
| `to`, `as` | Conversion (`toResponse()`, `asReadOnlyList()`) |
| `with` | Returns a modified copy of an immutable value (`withEmail(...)`) |
| `calculate`, `compute` | Non-trivial derivation |
| `validate` | Throws or returns validation errors; `isValid` returns a boolean |
| `require`, `ensure` | Guard that throws when a precondition fails |
| `load`, `fetch` | Signals I/O or noticeable cost |
| `on<Event>`, `handle<Event>` | Event and message handlers |

**Booleans**: `isActive`, `hasPaid`, `canEnroll`, `shouldRetry`, `wasNotified`. Never `flag`,
`check`, `status` or `ok` for a boolean.

**Collections**: plural nouns (`students`); maps say key and value (`tutorsById`,
`sessionCountByTutor`); sets name their members (`enrolledStudentIds`).

**Tests**: name the behaviour, not the method alone. Pick one style per repository:
`enroll_whenSessionIsFull_throwsSessionFullException()` in Java, or a sentence in
`@DisplayName("rejects enrollment when the session is full")`; in Python
`test_enroll_rejects_student_when_session_is_full`.

## 4. Words to avoid and what to use instead

| Avoid | Why | Prefer |
| --- | --- | --- |
| `data`, `info`, `item`, `object`, `thing`, `value` | Says nothing | The domain noun: `invoice`, `enrollmentRequest` |
| `temp`, `tmp`, `foo`, `x`, `obj` (outside tiny scopes) | No intent | The role: `pendingRefund` |
| `Manager`, `Processor`, `Handler`, `Helper`, `Util(s)` | Magnet for unrelated code | What it does: `FeeCalculator`, `PasswordHasher`, `DateRanges` |
| `doStuff`, `process`, `handle`, `run`, `execute` alone | Vague verb | Specific verb: `applyLateFees`, `sendReminderEmail` |
| `new`, `old`, `2`, `final`, `copy` in names | Describes history, not meaning | What actually differs |
| `list`, `arr`, `map`, `dict` suffixes | Encodes the type | Plurals and `byKey` names |
| Abbreviations (`stdnt`, `calcAmt`, `usrMgr`) | Hard to read and search | Full words |
| Negated booleans (`isNotValid`, `disableCache = false`) | Double negatives | `isValid`, `cacheEnabled` |

## 5. Formatting

- The formatter is the authority. Never hand-format against it and never reformat code I am
  not otherwise changing; if a file needs reformatting, that is its own `style:` commit.
- Standard tools: Java uses google-java-format through Spotless (or the project's Checkstyle or
  IDE profile); Python uses the Ruff formatter; JavaScript and TypeScript use Prettier; Go uses
  `gofmt`; Terraform uses `terraform fmt`; shell uses `shfmt`; SQL uses `sqlfluff` or
  `pg_format`.
- Commit an `.editorconfig` so every editor agrees on charset (UTF-8), line endings (LF),
  final newline, trailing whitespace and indentation.
- Line length follows the formatter: 100 for Google Java Style, 88 for Ruff and Black, 80 by
  default for Prettier.
- Imports: no wildcard imports in Java, sorted and grouped, nothing unused.
- Order class members so the file reads top-down like a newspaper: constants, fields,
  constructors, public methods, then private helpers (near their first caller or grouped at the
  end, matching the codebase).
- Blank lines separate ideas; related lines stay together. One statement per line. Always use
  braces for `if`/`for`/`while` bodies in brace languages.

## 6. Comments and doc comments

**Write comments that carry information the code cannot:**

- Why the code is the way it is: the business rule, the constraint, the trade-off.
- Warnings: "Order matters: the audit row must be written before the balance update."
- References: issue numbers, RFCs, specs, links to an ADR or the bug report that motivated an
  odd-looking line.
- Clarification of something inherently dense (a regex, a bit trick), with an example.
- TODOs that point to a tracked issue: `// TODO(#88): paginate once a tutor exceeds 500 sessions`.

**Delete comments that only repeat or rot:**

- Restating the code: `i++; // increment i`.
- Narration, which AI-written code is prone to: `// Now we loop through the students`,
  `// Updated to use the new API`, `// This fixes the bug`. The commit message holds history.
- Journal and attribution comments: `// Added by ... on ...`.
- Commented-out code: git remembers it.
- Closing-brace comments (`} // end if`): the function is too long; extract instead.
- Doc comments that add nothing (`/** Returns the name. */` on `getName()`); omit them for
  trivial accessors unless the project requires them.

**Doc comments on public APIs** state the contract: a one-sentence summary, what each parameter
must be, what is returned (including the empty case), which errors are raised and when, and
thread-safety if it matters.

```java
/**
 * Enrolls a student in a tutoring session.
 *
 * @param studentId id of an existing, active student
 * @param sessionId id of a session that has not started yet
 * @return the created enrollment
 * @throws SessionFullException if the session has reached its capacity
 * @throws EntityNotFoundException if either id does not exist
 */
Enrollment enroll(long studentId, long sessionId);
```

```python
def enroll(student_id: int, session_id: int) -> Enrollment:
    """Enroll a student in a tutoring session.

    Args:
        student_id: ID of an existing, active student.
        session_id: ID of a session that has not started yet.

    Returns:
        The created enrollment.

    Raises:
        SessionFullError: If the session has reached its capacity.
        NotFoundError: If either ID does not exist.
    """
```

Enforce doc comments where the tooling allows, scoped to public APIs so internals aren't padded
with empty comments: Checkstyle's `MissingJavadocMethod` and `MissingJavadocType` (scope public)
for Java, Ruff's pydocstyle rules (`D1` for missing docstrings, with a `convention`) for Python,
and TypeDoc's `validation.notDocumented` or eslint-plugin-jsdoc for TypeScript.

## 7. Readability techniques

- **Guard clauses** handle invalid or trivial cases first and return, so the main path is not
  nested.
- **Explaining variables** name a complex condition:
  `boolean isEligibleForSiblingDiscount = family.size() > 1 && family.hasActiveEnrollment();`
- **Named constants or enums** replace magic numbers and strings:
  `MAX_SESSION_CAPACITY = 12`, `Role.ADMIN` rather than `1`.
- **Small scopes**: declare variables where they are first needed, keep them `final`/`const`
  where possible, avoid reusing a variable for two meanings.
- **One idea per line**; no nested ternaries; no clever one-liners that need a comment to decode.
- **Idioms of the language**: enhanced `for` and streams in Java (streams only when they read
  better than a loop, and never for side effects), comprehensions in Python (one level, not
  three), `const` and destructuring in TypeScript.
- **Symmetry**: what opens also closes in the same function (`open`/`close`, `lock`/`unlock`,
  `begin`/`commit`), preferably through try-with-resources, context managers or `finally`.
- **Consistency**: the same problem solved the same way everywhere in the codebase.

## 8. A worked before-and-after

Before: vague names, a flag parameter, deep nesting, magic numbers, a swallowed exception.

```java
public List<Object> proc(List<Student> l, boolean f) {
    List<Object> res = new ArrayList<>();
    for (Student s : l) {
        if (s != null) {
            if (s.getStatus() == 1) {
                if (f) {
                    try {
                        res.add(calc(s));
                    } catch (Exception e) {
                        // ignore
                    }
                } else {
                    res.add(s);
                }
            }
        }
    }
    return res;
}
```

After: intent-revealing names, two functions instead of a flag, guard clauses, an enum, and
errors that propagate with context (the caller decides what a failed fee calculation means).

```java
public List<Student> activeStudents(List<Student> students) {
    return students.stream()
            .filter(Objects::nonNull)
            .filter(student -> student.status() == StudentStatus.ACTIVE)
            .toList();
}

public List<Invoice> invoicesForActiveStudents(List<Student> students) {
    return activeStudents(students).stream()
            .map(feeCalculator::invoiceFor) // throws FeeCalculationException with the student id
            .toList();
}
```
