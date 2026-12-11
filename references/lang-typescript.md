# TypeScript and JavaScript

TypeScript's types are a design tool, but they vanish at runtime. Strict compiler settings
catch mistakes inside the program; runtime validation guards its edges.

## Contents

1. Runtime and package management
2. Compiler settings
3. Linting and formatting
4. Style and idioms
5. Types
6. Asynchrony and errors
7. Validating data at the boundaries
8. Security
9. React notes
10. Testing
11. Layout
12. Checklist

---

## 1. Runtime and package management

- Use an active LTS release of Node.js, pinned in `.nvmrc` and the `engines` field.
- Use one package manager per repository, with its version pinned (`packageManager` field), and
  commit its lockfile. CI installs exactly what is locked: `npm ci` or
  `pnpm install --frozen-lockfile`.

## 2. Compiler settings

`tsconfig.json` starts strict:

```json
{
  "compilerOptions": {
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "noImplicitOverride": true,
    "noFallthroughCasesInSwitch": true,
    "forceConsistentCasingInFileNames": true,
    "isolatedModules": true,
    "verbatimModuleSyntax": true
  }
}
```

Run `tsc --noEmit` in CI as the type check, even when a bundler builds the code.

## 3. Linting and formatting

- ESLint flat config (`eslint.config.js`) with typescript-eslint's type-checked recommended rules.
  Make sure `no-floating-promises`, `no-misused-promises`, `no-explicit-any` and
  `consistent-type-imports` are on.
- Prettier formats; `eslint-config-prettier` stops the two from fighting.

## 4. Style and idioms

- `const` by default, `let` only when reassigning, never `var`. Always `===`.
- Named exports, unless a framework requires default exports.
- Small modules and pure functions; classes only where they model state and behaviour well.
- `??` for defaults when `0` or `""` are valid values; optional chaining `?.` for genuinely
  optional paths.
- Avoid the non-null assertion `!` and `as` casts, except right after validation.
- Prefer string-literal unions (`type Status = "active" | "suspended"`) or `as const` objects to
  `enum`.
- `readonly` arrays and properties for data that shouldn't change.

## 5. Types

- No `any`. Use `unknown` and narrow it.
- Discriminated unions with an exhaustive `switch`, so a new variant is a compile error:

  ```ts
  type PaymentResult =
    | { kind: "paid"; receiptId: string }
    | { kind: "declined"; reason: string };

  function describe(result: PaymentResult): string {
    switch (result.kind) {
      case "paid":
        return `Paid, receipt ${result.receiptId}`;
      case "declined":
        return `Declined: ${result.reason}`;
      default: {
        const unreachable: never = result;
        throw new Error(`Unhandled payment result: ${JSON.stringify(unreachable)}`);
      }
    }
  }
  ```

- Model domain ids as branded types when mixing them up would be costly.
- Let types flow from schemas and function signatures instead of repeating them.

## 6. Asynchrony and errors

- `async`/`await` everywhere; every promise is awaited, returned or explicitly handled.
- Run independent work concurrently with `Promise.all`; use `Promise.allSettled` when partial
  failure is acceptable, then inspect each result.
- Time out network calls: `fetch(url, { signal: AbortSignal.timeout(5_000) })`.
- Throw `Error` subclasses with `cause`; `catch (error: unknown)` and narrow
  (references/errors-and-logging.md).

## 7. Validating data at the boundaries

- Validate everything from outside the program (request bodies, query strings, environment
  variables, API responses, `localStorage`) with a schema library such as zod or valibot, and
  derive the static type from the schema.
- Parse `process.env` once at startup into a typed, validated config object.
- Only explicitly public variables (`VITE_*`, `NEXT_PUBLIC_*`) may reach a browser bundle, and
  they never hold secrets.

## 8. Security

- Avoid XSS sinks: `innerHTML`, `outerHTML`, `document.write`, `dangerouslySetInnerHTML`, `eval`,
  `new Function`. When HTML from outside is unavoidable, sanitise it with DOMPurify.
- Set a Content-Security-Policy. Protect cookie-authenticated state changes against CSRF. Keep
  session tokens in `HttpOnly`, `Secure`, `SameSite` cookies.
- In Express, add security headers (helmet), rate limiting and request size limits.
- Prevent prototype pollution: never deep-merge untrusted objects into plain objects; use `Map`
  for dictionaries keyed by user input.
- Use `crypto.randomUUID()` and `crypto.getRandomValues()` for identifiers and tokens.
- Check every new package before installing it (exact name, publisher, downloads, repository) and
  be wary of install scripts.

## 9. React notes

- Function components and hooks; `PascalCase` component names; typed props.
- Stable `key`s from data ids, never array indexes for lists that change.
- Derive values instead of syncing state with effects; keep `useEffect` for real side effects.
- Keep state close to where it is used; reach for context sparingly.
- Accessibility is part of correctness: semantic elements, labels, alt text, keyboard support;
  lint with eslint-plugin-jsx-a11y.
- Fetch data with a library (for example TanStack Query) that handles loading, error and caching
  states.

## 10. Testing

- Vitest or Jest for units; Testing Library queries by role and label, the way users find
  elements; MSW to mock the network; Playwright for end-to-end journeys.
- Never commit `.only`; use fake timers instead of real waits.

## 11. Layout

- `src/` organised by feature; tests next to the code (`enrollment.test.ts`) or in `tests/`,
  consistently.
- `kebab-case` file names (or the framework's convention, such as `PascalCase.tsx` components).
- Use barrel files (`index.ts` re-exports) sparingly; they invite import cycles and slow tooling.

## 12. Checklist

- [ ] Node LTS and package manager pinned; lockfile committed; CI uses a frozen install
- [ ] `strict` TypeScript and `tsc --noEmit` clean; no `any`
- [ ] ESLint (type-checked rules) and Prettier clean
- [ ] Every promise handled; network calls time out
- [ ] External data validated with schemas; environment parsed at startup
- [ ] No unsafe HTML sinks; secrets never reach the browser
- [ ] Tests query like users do; no `.only`
