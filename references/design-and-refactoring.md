# Design and refactoring

Good design is what makes the next change cheap. Each principle here is a tool with a cost; the
skill is knowing when it pays. Default to the simplest design that meets today's requirements,
and add structure only when real change pressure shows up.

## Contents

1. Core principles
2. SOLID, applied with judgment
3. Function design
4. Class and module design
5. Designing for testability
6. Code smells and the refactoring for each
7. Refactoring safely, step by step
8. Complexity budget
9. Refactor or rewrite?

---

## 1. Core principles

- **KISS.** Choose the most straightforward solution that fully meets the requirement. Clever
  code is a cost every future reader pays.
- **YAGNI.** Don't build features, options, hooks or abstractions for needs that don't exist
  yet. Coding agents (me included) over-engineer by default; this is the main correction.
- **DRY is about knowledge, not text.** Every business rule should have one authoritative
  home. Two snippets that look alike but encode different rules may stay separate. Tolerate
  duplication twice and extract on the third occurrence: the wrong abstraction costs more than
  a little duplication, because every caller then bends around it.
- **Separation of concerns.** Transport (HTTP, CLI), application flow, domain rules,
  persistence and external integrations live in different units.
- **High cohesion, low coupling.** Things that change together live together; things that
  change for different reasons are separated and talk through narrow interfaces.
- **Composition over inheritance.** Inheritance couples a subclass to its parent's
  implementation (the fragile base class problem). Prefer delegation and small interfaces.
  Inheritance is fine for genuine is-a taxonomies with stable contracts, sealed hierarchies and
  frameworks that require it.
- **Law of Demeter.** A method talks to itself, its fields, its parameters and objects it
  creates, not to their internals. `order.getCustomer().getAddress().getCity()` reaches across
  three ownership boundaries; ask for what you need (`order.shippingCity()`) or pass it in.
  Fluent builders and stream pipelines are not violations: they keep returning the same kind
  of object.
- **Tell, don't ask.** Put behaviour next to the data it uses (`invoice.applyLateFee(policy)`)
  instead of pulling data out, deciding elsewhere and pushing results back.
- **Immutability by default.** Immutable objects are thread-safe, easy to reason about and
  safe to share. Mutate only where it buys something measurable.
- **Make illegal states unrepresentable.** Encode invariants in types: an `EmailAddress` value
  object that validates in its constructor; a sealed `PaymentState` hierarchy instead of a
  status string plus nullable fields; non-null by default.
- **Fail fast.** Detect bad input and broken invariants at the boundary, loudly, with context.
- **Functional core, imperative shell.** Keep decisions in pure functions and push I/O to the
  edges. Pure code is trivial to test and reason about.
- **Least astonishment.** An API does what its name says and nothing else.
- **Leave touched code a little better, within scope.** Improve the lines the task already
  touches; larger cleanups get their own `refactor:` PR.

## 2. SOLID, applied with judgment

### S: Single Responsibility

A module should have one reason to change, meaning one actor or stakeholder whose needs drive
its changes. Test: describe the class without "and". `Book` holding text and `BookPrinter`
handling output is the classic split.

Misapplied, it produces "ravioli code": dozens of one-method classes that make a simple flow
impossible to follow. Split when responsibilities change for different reasons, not to hit a
line count.

### O: Open/Closed

Design so that the kinds of change you *expect* can be made by adding code rather than editing
code that already works. Use polymorphism, strategies or plug-in points at real variation points.

The common textbook example, subclassing `Guitar` into `SuperCoolGuitarWithFlames` to add a
field, shows inheritance, not open/closed design, and it scales badly (`FlamesGuitar`,
`StripesGuitar`, `FlamesAndStripesGuitar`...). If guitars genuinely vary in decoration, model the
variation as a component: `new Guitar(make, model, Finish.flames(Color.RED))`.

A better example is a rule that has already varied, such as fee policies:

```java
public interface FeePolicy {
    Money feeFor(Enrollment enrollment);
}

final class StandardFeePolicy implements FeePolicy { /* ... */ }
final class SiblingDiscountFeePolicy implements FeePolicy { /* ... */ }

final class InvoiceService {
    private final FeePolicy feePolicy;

    InvoiceService(FeePolicy feePolicy) {
        this.feePolicy = feePolicy;
    }

    Invoice invoiceFor(Enrollment enrollment) {
        return new Invoice(enrollment.id(), feePolicy.feeFor(enrollment));
    }
}
```

A new policy is a new class; `InvoiceService` stays untouched. Open/closed is not a ban on
editing: bugs get fixed in place, and designs get improved. Apply it after the second or third
real variant appears; before that it is speculative generality.

### L: Liskov Substitution

Any subtype must work wherever its base type is expected, without surprises: no stronger
preconditions, no weaker guarantees, no broken invariants, no new failures for supported
operations. Red flags: an override that throws `UnsupportedOperationException`, an empty
override, callers that check `instanceof` to special-case a subtype.

In the `Car`/`ElectricCar` example, `turnOnEngine()` leaks an implementation detail into the
abstraction, and the electric car can only "implement" it by throwing (and `AssertionError` is
reserved for "this cannot happen", never for API misuse). Fix the abstraction, not the subclass:

```java
public interface Car {
    void start();          // MotorCar starts its engine; ElectricCar powers up its drive system
    void accelerate(int throttlePercent);
}
```

### I: Interface Segregation

Clients should not depend on methods they don't use. Split fat interfaces by the role each client
needs (`BearCleaner`, `BearFeeder`, `BearPetter`). Define small interfaces near the code that
consumes them. Misapplied, every class gets a one-method interface with a single implementation,
which is noise.

### D: Dependency Inversion

High-level policy should not depend on low-level detail; both depend on an abstraction owned by
the policy side. In practice: business code depends on `StudentRepository`, `Clock`,
`NotificationSender`; the composition root (`main`, or the DI container) wires in
`JdbcStudentRepository`, `Clock.systemUTC()`, `SmtpNotificationSender`. Inject through
constructors and keep fields `final`.

Dependency inversion is about the direction of dependencies across I/O boundaries. It does not
mean an interface for every class: inject concrete classes for in-process logic that has no
second implementation and needs no test seam.

## 3. Function design

- **One purpose, one level of abstraction.** A function either orchestrates steps or performs
  one detailed step, not both. Reading top-down, each function should introduce the next level
  of detail.
- **Size.** At about 10 lines, ask whether it still does one thing. Past about 30 lines it needs
  a reason; a flat `switch` mapping or a builder chain can be long and still clear.
- **Parameters.** Three or fewer, four at most. Beyond that, introduce a parameter object or a
  builder. Never a boolean that switches between two behaviours (`render(true)`): write two
  functions. A boolean that only tunes one behaviour is acceptable when it is passed by name
  (`sorted(items, reverse=True)`, a keyword-only `strict=True`). No output parameters. Don't
  accept `null` to mean "not provided"; use an overload, a builder or a default.
- **Return values.** Never return `null` for a collection: return an empty one. For a single
  value that may be absent, use the language's option type (`Optional` as a return type in Java,
  `X | None` in Python, `T | undefined` in TypeScript).
- **Side effects are explicit.** A function's name admits what it changes. Don't mutate
  arguments unless that is the function's stated purpose.
- **Command-query separation.** A function changes state or answers a question, not both.
- **Prefer pure functions** for calculations and decisions; keep I/O in thin outer functions.
- **Order**: public entry points first, helpers after them, in the order they are called.

## 4. Class and module design

- **Size signals, not limits.** More than about 200 to 300 lines, more than about ten public
  methods, or fields used by only some methods all prompt a responsibility check.
- **Minimal public surface.** Default to the narrowest visibility (package-private in Java,
  module-private in Python and TypeScript). Every public member is a promise.
- **Constructors** validate arguments and assign fields. No I/O, no heavy computation, no
  starting threads. Use named static factories for clarity: `Money.ofMinorUnits(1500, "GHS")`.
- **Value objects** for domain primitives (`EmailAddress`, `Money`, `StudentId`, `DateRange`):
  they validate once and make parameter mix-ups a compile error.
- **Records and data classes** are right for DTOs and value objects. Domain behaviour belongs with
  the data it uses; a model with no behaviour plus services full of `getX()` calls is a sign that
  logic sits in the wrong place.
- **Layering for a typical backend**, with dependencies pointing inward:
  1. transport (controller, CLI handler): parse, validate shape, map to commands, map results to
     responses;
  2. application service: one method per use case, transaction boundaries, orchestration;
  3. domain: entities, value objects, rules; no framework or I/O;
  4. infrastructure: repositories, HTTP clients, message senders, implementing ports the inner
     layers define.
  Map persistence entities to DTOs at the edge; never expose database rows directly as an API.
- **Package by feature** (`students/`, `sessions/`, `billing/`) for anything beyond a small app,
  so a feature's code lives together. Package by layer is acceptable in small projects or when
  the codebase already does it. No cyclic dependencies between packages or modules.
- **Configuration** lives in one typed place, is validated at startup, and is injected, never
  read ad hoc from the environment deep inside business code.

## 5. Designing for testability

These flaws come from Google's Guide to Writing Testable Code. Each still holds, with some
modern nuance.

| Flaw | Warning signs | Fix | Nuance |
| --- | --- | --- | --- |
| Constructor does real work | `new` of collaborators or static calls in a constructor or field initialiser; control flow or I/O in a constructor; objects needing an `init()` call afterwards | Inject collaborators; use a factory or builder for complex object graphs | Creating simple values and empty collections in a constructor is fine |
| Digging into collaborators | Objects passed in only to reach other objects; chains with more than one dot through other objects' internals; parameters named `context`, `environment`, `container`, `manager` | Ask for exactly what you need | Fluent APIs are fine |
| Global state and singletons | Mutable static fields, singletons, registries, service locators, static initialisers | Pass dependencies explicitly; let the composition root own lifetimes | Pure, stateless static helpers (`Math.max`) and true constants are fine; statics that read time, randomness, environment or files are not |
| Class does too much | Its summary needs "and"; newcomers can't grasp it quickly; fields used by only some methods; static methods that only work on their parameters | Extract classes along responsibilities | Size alone isn't the test; reasons to change are |

Two more that cause most flaky or untestable code:

- **Hidden time and randomness.** `LocalDate.now()`, `System.currentTimeMillis()`,
  `Math.random()`, `uuid4()` called inside business logic. Inject a `Clock` (or a time-provider
  function) and a random source, so tests can fix them.
- **I/O inside decisions.** A rule that queries the database midway cannot be unit-tested.
  Load the data first, decide in pure code, then write the result.

## 6. Code smells and the refactoring for each

A smell is a prompt to look closer, not proof of a problem.

| Group | Smell | What you see | Usual refactoring | Modern nuance |
| --- | --- | --- | --- | --- |
| Bloaters | Long method | Hard to name, scrolls, mixed abstraction levels | Extract Method; Decompose Conditional; Replace Temp with Query | About 10 lines is a trigger to look, not a limit |
| | Large class | Many fields and methods, several responsibilities | Extract Class; Extract Subclass/Interface | |
| | Primitive obsession | Strings for emails and phone numbers, ints for money, `USER_ADMIN_ROLE = 1` | Replace Primitive with Value Object; Replace Type Code with Enum or sealed type | |
| | Long parameter list | More than three or four parameters | Introduce Parameter Object; Preserve Whole Object; Builder | |
| | Data clumps | The same group of values travels together (host, port, user, password) | Extract Class (`DatabaseConfig`) | |
| OO abusers | Switch on type | The same `switch`/`if` chain on a type code in several places | Replace Conditional with Polymorphism; enum with behaviour | A single exhaustive `switch` over a sealed type (Java 21+) is good design: the compiler flags missing cases |
| | Temporary field | Fields that are only set in some situations | Extract Class; Introduce Null Object | |
| | Refused bequest | Subclass ignores or overrides inherited behaviour to throw | Replace Inheritance with Delegation | Usually also a Liskov violation |
| | Alternative classes, different interfaces | Two classes do the same job with different method names | Rename Method; Extract Superclass or Interface | |
| Change preventers | Divergent change | One class changes for many unrelated reasons | Extract Class per reason | |
| | Shotgun surgery | One change forces edits in many classes | Move Method/Field; Inline Class to gather the logic | |
| | Parallel inheritance | Each subclass here needs a matching subclass there | Move Method so one hierarchy refers to the other, then collapse | |
| Dispensables | Comments compensating for unclear code | Comments explain *what* | Rename; Extract Method; Introduce Assertion | *Why*-comments are valuable; keep them |
| | Duplicate code | Near-identical fragments | Extract Method; Pull Up Method; Form Template Method | Rule of three; duplicate knowledge is the real problem |
| | Lazy class | A class that no longer pays its way | Inline Class; Collapse Hierarchy | |
| | Data class | Only fields and accessors, logic lives elsewhere | Move Method next to the data; Encapsulate Field | Records and DTOs at boundaries are fine |
| | Dead code | Unused variables, parameters, methods, classes, flags | Delete it | Git keeps the history |
| | Speculative generality | Abstract classes with one subclass, unused hooks, parameters never varied, "just in case" options | Collapse Hierarchy; Inline Class; Remove Parameter | The most common AI over-engineering pattern |
| Couplers | Feature envy | A method uses another object's data more than its own | Move Method; Extract then Move | |
| | Inappropriate intimacy | Classes reach into each other's internals | Move Method/Field; Hide Delegate; Change Bidirectional to Unidirectional | |
| | Message chains | `a.b().c().d()` across ownership boundaries | Hide Delegate; Extract then Move | Fluent APIs are fine |
| | Middle man | A class that only delegates | Remove Middle Man; Inline | Facades and adapters at system boundaries are legitimate |
| AI-typical | Error masking | `catch` returning defaults, `except: pass`, log-and-continue | Let it propagate or translate with context | See references/errors-and-logging.md |
| | Over-defensive code | Null checks and validation repeated at every layer | Validate once at the boundary; non-null types inside | |
| | Duplicate helpers | A new utility that already exists elsewhere in the repo | Delete it and reuse the existing one | Search before writing |
| | Inconsistent idioms | New code solves a solved problem in a new way | Rewrite to the codebase's established pattern | |

## 7. Refactoring safely, step by step

1. **Tests first.** Make sure tests pin down the current behaviour. For legacy code without
   tests, write characterisation tests that record what the code does today, even if it is
   wrong, so you notice any change.
2. **Small steps.** One mechanical transformation at a time; run the tests after each; commit
   at every green point.
3. **Use automated refactorings** (rename, extract, inline, move, change signature) in the IDE or
   language server where available; they update every reference.
4. **Never mix refactoring and behaviour change** in one commit. `refactor:` commits must leave
   behaviour identical, and the tests prove it.
5. **Keep public APIs stable.** Deprecate first, migrate callers, then remove in a later
   release (expand, migrate, contract).
6. **For large changes**, use incremental techniques: Strangler Fig (route features to new code
   one at a time), Branch by Abstraction (introduce an interface, switch implementations
   behind it), and Parallel Change.
7. **Stop when it is good enough for the task.** Refactoring serves the next change; it is not
   an end in itself.

**Extract Method**: find a fragment with a purpose you can name; create a method named for that
purpose; move the fragment; pass in the variables it reads (or replace temporaries with query
methods); return the one value it changes, if any; replace the original fragment with a call;
run the tests; then look for other copies of the fragment to replace with the same call.

**Extract Class**: decide how responsibilities split; create the new class; link old to new in
one direction; move fields, then methods (private ones first), running tests after each move;
rename the old class if its role changed; choose the new class's visibility deliberately; remove
any two-way dependency that remains.

## 8. Complexity budget

- Cyclomatic complexity at most about 10 per function; cognitive complexity at most about 15.
- Nesting at most three levels.
- Measure with tools rather than guessing: PMD or Sonar rules for Java, Ruff's `C901` for
  Python, ESLint's `complexity` rule for TypeScript.
- A function over budget is split, or documented with the reason it must stay whole.

## 9. Refactor or rewrite?

Refactor incrementally almost always: it keeps the system working and the knowledge embedded in
old code. Consider a rewrite only when the existing design blocks every required change, tests
can pin down the expected behaviour, and there is a migration plan that runs old and new side by
side. Never start a rewrite as an unasked side effect of another task.
