# Testing

Tests are the proof that code works and the safety net that lets it change. A test suite is
judged by two questions: does it fail when behaviour breaks, and does it stay green when
behaviour is preserved but the implementation changes?

## Contents

1. What to test
2. The test portfolio
3. Writing a good test
4. Test data
5. Test doubles
6. Determinism and isolation
7. Bug fixes and test-first work
8. Coverage and mutation testing
9. Flaky tests
10. Test integrity rules
11. Tooling quick reference
12. Checklist

---

## 1. What to test

- **Behaviour callers can observe**: return values, state changes visible through the public
  API, persisted rows, emitted events and messages, HTTP responses.
- **Every acceptance criterion** gets at least one test.
- **Edge cases**, deliberately:
  - null / `None` / `undefined`, empty strings and collections, exactly one element;
  - boundaries: 0, 1, max, max + 1, negatives;
  - invalid formats, duplicates, surrounding whitespace, non-ASCII text (`Zoë`, `Nana Ɔfori`);
  - very large inputs and pagination limits;
  - dates: time zones, daylight-saving changes, leap years, month ends;
  - every role or permission level that can call the code;
  - failing dependencies: timeouts, 5xx responses, constraint violations;
  - repeated requests (idempotency) and concurrent access where relevant.
- **Don't test**: library or framework internals, trivial accessors, private methods directly
  (go through the public API), or exact call sequences unless the interaction *is* the behaviour
  ("sends exactly one reminder email").

## 2. The test portfolio

| Kind | Scope | Speed | How many |
| --- | --- | --- | --- |
| Unit | Domain logic, calculations, validation, mapping; no I/O | Milliseconds | Many |
| Integration | Repositories and SQL against a real database, HTTP layer, serialization, migrations, transactions | Seconds | Enough to cover every adapter |
| Contract | API shape between services (OpenAPI validation, consumer-driven contracts) | Seconds | Per external interface |
| End-to-end | Critical user journeys through the deployed stack | Slow | Few |

- Test SQL against the same database engine and major version as production, using
  Testcontainers. In-memory substitutes such as H2 accept SQL that PostgreSQL rejects and the
  reverse, so they prove little about real queries.
- Avoid the "ice-cream cone" (mostly manual and end-to-end tests): slow, flaky, and they point
  at symptoms rather than causes.

## 3. Writing a good test

- **Name the behaviour.** Choose one style per repository:
  `enroll_whenSessionIsFull_throwsSessionFullException`, or a `@DisplayName` sentence, or
  `test_enroll_rejects_student_when_session_is_full`.
- **Arrange, act, assert**, separated by blank lines. One behaviour per test; several assertions
  are fine when they describe one outcome (use `assertAll` or soft assertions).
- **No logic in tests**: no `if`, loops or try/catch. Use parameterised tests for tables of
  cases and the framework's exception assertions for errors.
- **Assert precisely**: specific values, not just "not null". For exceptions, check the type
  *and* the message or fields.
- **Show what matters, hide what doesn't**: values that drive the outcome appear in the test;
  irrelevant setup lives in builders.
- **F.I.R.S.T.**: fast, independent, repeatable, self-validating, timely.
- Test code meets production standards (names, structure), but prefers clarity over DRY: a
  little repetition that keeps each test readable on its own is fine.

```java
@Test
@DisplayName("rejects enrollment when the session is full")
void enroll_whenSessionIsFull_throwsSessionFullException() {
    Session session = aSession().withCapacity(1).withEnrolledStudents(1).build();
    sessions.save(session);

    assertThatThrownBy(() -> enrollmentService.enroll(STUDENT_ID, session.id()))
            .isInstanceOf(SessionFullException.class)
            .hasMessageContaining("capacity 1");
}

@ParameterizedTest(name = "{0} enrolled of 12 -> has capacity: {1}")
@CsvSource({"0, true", "11, true", "12, false"})
void hasCapacity_reflectsEnrolledCount(int enrolled, boolean expected) {
    Session session = aSession().withCapacity(12).withEnrolledStudents(enrolled).build();

    assertThat(session.hasCapacity()).isEqualTo(expected);
}
```

```python
@pytest.mark.parametrize(("enrolled", "expected"), [(0, True), (11, True), (12, False)])
def test_has_capacity_reflects_enrolled_count(enrolled: int, expected: bool) -> None:
    session = make_session(capacity=12, enrolled=enrolled)

    assert session.has_capacity() is expected
```

## 4. Test data

- Use **test data builders** with sensible defaults (`aStudent().withEmail("ama@example.com").build()`)
  or factories (`factory_boy` in Python). Set only the fields the test cares about.
- Use reserved example domains (`example.com`, `example.org`) and invented names. Never real
  personal data, never production dumps.
- Generate unique values (sequences) so tests don't collide when run in parallel.
- Keep fixtures small and local to the tests that use them; avoid one giant shared seed file.
- Reset state between tests: roll back a transaction per test or truncate tables; start a fresh
  container per test class or suite.

## 5. Test doubles

- **Real objects** for value objects and pure logic: no doubles needed.
- **Fakes** (working in-memory implementations of your own ports, such as
  `InMemoryStudentRepository`) for interfaces you own: fast and realistic.
- **Stubs** return canned answers. **Mocks** verify interactions; use them only when the
  interaction is the behaviour under test.
- **Don't mock what you don't own.** Wrap a third-party client in your own adapter, test the
  adapter with integration tests (Testcontainers, WireMock, MSW), and fake the adapter elsewhere.
- Never mock the class under test, value objects, or chains of mocks returning mocks (a sign of
  digging through collaborators).
- Don't over-verify; asserting every interaction makes tests break on harmless refactors.

## 6. Determinism and isolation

- **Time**: inject a `Clock` or "now" provider and fix it in tests; use fake timers in
  JavaScript. Never `sleep` to wait for something.
- **Randomness**: inject a seeded random source.
- **Asynchrony**: wait for a condition with a timeout (Awaitility in Java, polling helpers
  elsewhere), not a fixed delay.
- **Order independence**: every test builds its own state; no mutable statics; the suite passes
  in random order and in parallel.
- **No external network** in unit tests; integration tests use containers or local stubs.
- **File system**: temporary directories (`@TempDir`, `tmp_path`).
- **Locale and time zone**: set them explicitly in tests that format dates, numbers or text.

## 7. Bug fixes and test-first work

- For a bug: write a test that reproduces it and watch it fail, then fix the code and watch it
  pass. Commit the test with the fix and reference the issue in the commit message.
- For logic-heavy code, red-green-refactor (test-driven development) is a strong default. At
  minimum, tests are written alongside the code and land in the same commit.
- Before refactoring untested code, write characterisation tests that pin down current
  behaviour.

## 8. Coverage and mutation testing

- Line coverage shows what is *not* tested; it cannot show that tested code is tested well.
- Follow the project's coverage gate if it has one. Whatever the number, changed code should be
  covered, and critical logic (money, authorisation, data integrity) should have its branches
  covered.
- Never write assertion-free tests to raise coverage.
- Mutation testing (PIT for Java, mutmut for Python, Stryker for JavaScript and TypeScript)
  measures whether tests catch deliberately injected bugs; use it on critical modules.

## 9. Flaky tests

- A flaky test is a bug. Reproduce it by running it in a loop and in random order, then fix the
  root cause: timing, shared state, ordering, time zone, or a real external dependency.
- Quarantine only briefly, with a linked issue and an owner.
- Never add blind retries to get CI green.

## 10. Test integrity rules

- Never delete, skip or weaken a test to get a green build. Weakening includes loosening
  assertions, broadening the expected exception type, widening tolerances, catching exceptions
  inside the test, or reducing a test to "does not throw".
- Never special-case production code for test inputs, or detect the test environment to change
  behaviour.
- Never commit focused tests (`it.only`, `describe.only`, `fit`) or disabled tests (`@Disabled`,
  `@pytest.mark.skip`, `xit`) without an issue reference explaining when they come back.
- If a test is wrong because the requirement changed, update it in its own commit, and explain
  the change in the commit body and the PR.
- Review snapshot and golden-file updates line by line; never accept them wholesale.

## 11. Tooling quick reference

| Ecosystem | Core | Assertions and doubles | Integration | Coverage | Extras |
| --- | --- | --- | --- | --- | --- |
| Java | JUnit 6 (Jupiter API); Maven Surefire for unit, Failsafe for `*IT` | AssertJ, Mockito | Testcontainers, WireMock, Spring test slices | JaCoCo | PIT, jqwik, Awaitility, ArchUnit |
| Python | pytest | built-in `assert`, `unittest.mock` | testcontainers-python, respx or responses | pytest-cov | Hypothesis, factory_boy, mutmut |
| TypeScript / JS | Vitest or Jest | built-in, Testing Library | MSW, Testcontainers | V8 or Istanbul | Playwright, Stryker, fast-check |

## 12. Checklist

- [ ] Each behaviour change and acceptance criterion has a test; each bug has a regression test
- [ ] Edge cases and failure paths are covered, not only the happy path
- [ ] Tests are named for behaviour, follow arrange-act-assert, and contain no logic
- [ ] Tests are deterministic: no real clock, randomness, network or sleeps; order-independent
- [ ] Doubles used sparingly; nothing mocked that we don't own; nothing mocked under test
- [ ] SQL tested against the real database engine
- [ ] No weakened, skipped, focused or deleted tests without an explained reason
- [ ] The full suite was actually run, and its result is reported
