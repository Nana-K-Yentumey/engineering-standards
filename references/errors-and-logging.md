# Errors, logging and observability

A failure that is hidden is a failure that will be found later, by a user, at a worse time.
Mishandling of exceptional conditions is its own category in the OWASP Top 10:2025 (A10), and
error masking is one of the code-quality signals that has grown with AI-written code. Treat
this file as security guidance, not just style.

## Contents

1. The lab rules (AmaliTech Coding Standards: Java Edition §6)
2. Exceptions versus expected outcomes
3. Where to catch: a layer map
4. Writing good exceptions and messages
5. Language specifics
6. Validating input
7. Timeouts, retries and resource cleanup
8. Error responses from APIs
9. Logging
10. Observability
11. Checklist

---

## 1. The lab rules

Three principles: do not ignore caught exceptions, do not lose failed asynchronous work, and add
context when you rethrow. Logging an error and carrying on counts as ignoring it.

Three rules that follow from them:

1. Never write an empty `catch` block, or one that returns a default value as if nothing happened.
2. Catch an exception only where you can do something useful with it; otherwise let it travel.
3. A custom exception earns its place when its name tells the caller what went wrong and what they
   could do about it.

"Something useful" means one of:

- **Recover** with behaviour the specification defines (a documented fallback, not a silent
  default), and record that it happened (metric or log).
- **Retry** a transient failure of an idempotent operation, with a bound and backoff.
- **Translate** a low-level exception into the current layer's vocabulary, keeping the cause.
- **Add context** (which entity, which operation) and rethrow.
- **Handle at a boundary**: turn the failure into a response, an exit code or a dead-letter
  record, and log it once.

"Failed asynchronous work" means any future, promise, task, thread, scheduled job or message
handler. Each one must have its failure observed: awaited or joined, given an error callback, or
routed to a handler that records, retries or dead-letters it. Fire-and-forget work whose
exception nobody reads is the asynchronous form of an empty catch block.

## 2. Exceptions versus expected outcomes

- Use exceptions for exceptional conditions: violated preconditions, unavailable dependencies,
  corrupted state, bugs.
- Expected business outcomes ("not found", "session full", "invalid input") can be modelled as
  return types where the language makes that idiomatic (`Optional`, sealed result types, tagged
  unions) or as specific domain exceptions. Pick one approach per codebase and apply it
  consistently.
- Never use exceptions for ordinary control flow (ending a loop, choosing a branch).
- Java checked versus unchecked: checked exceptions for recoverable conditions the caller is
  expected to handle; unchecked for programming errors and conditions the caller cannot sensibly
  handle. Many modern codebases use unchecked domain exceptions; follow the codebase. Never declare
  `throws Exception`.

## 3. Where to catch: a layer map

| Layer | Catch? | What to do |
| --- | --- | --- |
| Infrastructure (repositories, HTTP clients, file and message I/O) | Only to translate | Wrap `SQLException`, `IOException`, client errors into a meaningful exception with the operation and ids, keeping the cause |
| Domain and application services | Rarely | Throw domain exceptions for rule violations. Catch infrastructure exceptions only to do something specific (retry an optimistic-lock conflict, run compensation) |
| Transport boundary (controller advice, error middleware) | Yes, once, centrally | Map known exceptions to responses (400, 404, 409, 422); for anything unexpected return a generic 500, log once with stack trace and correlation id |
| Background jobs and consumers | Yes, at the job boundary | Record the failure, retry with backoff or dead-letter, and alert; never let the worker die silently or skip the message silently |
| `main` / process entry point | Yes, as a last resort | Log, then exit with a non-zero code |

Log an error once, at the place that handles it. Intermediate layers wrap and rethrow without
logging, so one failure produces one log entry with one complete stack trace.

## 4. Writing good exceptions and messages

A good message says what failed, for which entity, what was expected versus found, and (when
useful) what to do next. Identify entities by id, never by personal data.

- Good: `Cannot enroll student 42 in session 7: session is full (capacity 12)`
- Bad: `Error occurred`, `Something went wrong`, `Invalid input`, `null`

Custom exception in Java:

```java
public final class SessionFullException extends RuntimeException {
    private final long sessionId;
    private final int capacity;

    public SessionFullException(long sessionId, int capacity) {
        super("Session " + sessionId + " is full (capacity " + capacity + ")");
        this.sessionId = sessionId;
        this.capacity = capacity;
    }

    public long sessionId() { return sessionId; }

    public int capacity() { return capacity; }
}
```

Translating with context and cause:

```java
try (PreparedStatement statement = connection.prepareStatement(INSERT_ENROLLMENT_SQL)) {
    statement.setLong(1, studentId);
    statement.setLong(2, sessionId);
    statement.executeUpdate();
} catch (SQLException e) {
    throw new RepositoryException(
            "Failed to insert enrollment for student " + studentId + " in session " + sessionId, e);
}
```

- Carry structured fields (ids, limits) so handlers can build responses without parsing text.
- Provide a `(message, cause)` constructor for any exception used to wrap others.
- Create a module base exception only if callers actually catch the base type.

## 5. Language specifics

**Java**

- Never catch `Throwable` or `Error`; catch `Exception` only at boundaries.
- Never call `e.printStackTrace()`; pass the exception as the last argument to the logger.
- On `InterruptedException`, restore the flag with `Thread.currentThread().interrupt()` and stop
  or propagate.
- Use try-with-resources for every `AutoCloseable` (connections, statements, result sets,
  streams); suppressed exceptions are preserved automatically.
- `CompletableFuture`: always `join()`, or attach `exceptionally`, `handle` or `whenComplete`.
  A task given to `ExecutorService.submit()` stores its exception in the returned `Future`; if no
  one calls `get()`, the failure is lost.
- Use `Objects.requireNonNull(value, "value")` for preconditions, not `assert` (assertions are
  disabled by default at runtime).

**Python**

- No bare `except:`, and never `except ...: pass`. Use `except Exception` only at boundaries.
- Chain with `raise ServiceError("context") from err`; re-raise unchanged with a bare `raise`.
- Inside an `except` block, `logger.exception("...")` records the traceback.
- Use `with` for resources. In asyncio, prefer `asyncio.TaskGroup` so failures propagate, and
  keep references to tasks created with `create_task` and await them.

**TypeScript and JavaScript**

- Throw `Error` objects or subclasses, never strings; chain with `new Error("context", { cause })`.
- Use `catch (error: unknown)` and narrow before use.
- Every promise is awaited or handled; enable the `no-floating-promises` lint rule. Use
  `Promise.allSettled` when partial failure is acceptable and inspect each result.
- Centralise HTTP error handling in the framework's error middleware.

## 6. Validating input

- Validate at every trust boundary: HTTP requests, CLI arguments, files, queue messages,
  environment configuration, and data from systems you don't control.
- Check type, shape, length, range and format against allowlists. Reject invalid input; don't
  silently "fix" it (documented normalisation such as trimming whitespace is fine).
- Use a schema or validation library: Jakarta Bean Validation, pydantic, zod.
- Report all field errors together for user-facing input.
- Inside the core, rely on validated types and invariants instead of re-checking at every layer.

## 7. Timeouts, retries and resource cleanup

- Every network call has explicit connect and read timeouts. Every database query has a timeout.
- Retry only transient failures (timeouts, 503, connection resets) of idempotent operations, with
  exponential backoff plus jitter, a maximum attempt count and respect for `Retry-After`. Log the
  final failure as an error; individual retries belong at debug level or in a metric.
- Protect callers from a failing dependency with a circuit breaker (for example Resilience4j).
- Bound queues, pools, payload sizes and pagination so a burst cannot exhaust resources.
- Fail closed: if an authorisation check or policy lookup errors, deny.

## 8. Error responses from APIs

Use Problem Details (RFC 9457, which replaced RFC 7807) for HTTP API errors:

```json
{
  "type": "https://api.example.com/problems/session-full",
  "title": "Session is full",
  "status": 409,
  "detail": "Session 7 has reached its capacity of 12 students.",
  "instance": "/api/v1/sessions/7/enrollments",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

- Use accurate status codes: 400 malformed request, 401 not authenticated, 403 not allowed, 404
  not found, 409 conflict with current state, 422 well-formed but semantically invalid, 429 rate
  limited, 500 unexpected server failure, 503 dependency unavailable.
- Never return stack traces, SQL, file paths, internal host names or library versions.
- Authentication errors don't reveal whether an account exists.

## 9. Logging

- Use the platform's logging framework (SLF4J with Logback or Log4j2, Python `logging` or
  structlog, pino in Node). No `System.out`, `print` or `console.log` in production code.
- Levels:
  - `ERROR`: an operation failed and someone may need to act.
  - `WARN`: something unexpected was handled, and it matters if it keeps happening.
  - `INFO`: significant business and lifecycle events (startup with a secret-free config summary,
    job finished, enrollment created).
  - `DEBUG` and `TRACE`: developer diagnostics, off in production by default.
- Use parameterised messages, with the exception last:
  `log.error("Payment failed for invoice {}", invoiceId, e);`
- Services log structured JSON with a correlation or request id (MDC in Java, `contextvars` in
  Python), service name and version.
- **Never log** passwords, tokens, API keys, session ids, full card numbers, national id numbers,
  health data, or whole request bodies containing personal data. Mask what you must show
  (`****1234`).
- **Neutralise log injection (CWE-117).** A user-supplied value containing CR or LF can forge
  log lines. Structured JSON logging escapes them; with plain-text logs, replace `\r`, `\n` and
  other control characters before logging. In Veracode's October 2026 measurements this was the
  weakest category for AI-generated code, so check it on every log line that includes input.
- Don't log inside tight loops; aggregate or sample.
- Security-relevant events (failed logins, access denied, repeated validation failures, admin
  actions) are logged with who, what, when and from where, and feed alerts (OWASP A09:2025,
  Security Logging and Alerting Failures).

## 10. Observability

- **Metrics**: RED for services (request rate, error rate, duration) and USE for resources
  (utilisation, saturation, errors), plus a few business metrics.
- **Tracing**: OpenTelemetry, with trace context propagated across services and trace ids in logs.
- **Health checks**: separate liveness (the process is alive) from readiness (it can serve traffic).
- **Alerts** fire on symptoms users feel (error rate, latency against objectives) and link to a
  runbook.

## 11. Checklist

- [ ] No empty catch, no silent default, no log-and-continue
- [ ] Every catch recovers, retries, translates, adds context, or is a boundary handler
- [ ] Rethrown exceptions carry context and the original cause
- [ ] No lost asynchronous failures (futures, promises, tasks, jobs, consumers)
- [ ] Input validated at the boundary with clear, aggregated errors
- [ ] Timeouts on every external call; retries bounded and only for idempotent operations
- [ ] Resources closed deterministically
- [ ] API errors use Problem Details and leak nothing internal
- [ ] Logs use the framework, the right level, parameters, correlation ids; no secrets or personal
      data; CR/LF neutralised in user input
