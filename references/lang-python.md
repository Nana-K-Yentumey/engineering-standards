# Python

Python's flexibility makes discipline matter more: a formatter, a linter, type hints and a
lockfile turn it into a language teams can maintain at scale.

## Contents

1. Versions and project setup
2. Tooling
3. Style and idioms
4. Type hints
5. Errors and logging
6. Modelling data
7. Security specifics
8. Testing
9. Layout and packaging
10. Checklist

---

## 1. Versions and project setup

- Use a supported CPython release. Python 3.15 is the newest (October 2026); Python 3.10 reached
  end of life in October 2026, so new projects start on a currently supported version. Pin it in
  `.python-version` and in `requires-python` in `pyproject.toml`.
- `pyproject.toml` is the single home for metadata and tool configuration.
- Use uv for environments, dependencies and the lockfile (`uv init`, `uv add`, `uv sync --locked`,
  `uv run ...`), unless the project already uses Poetry, PDM or pip-tools, in which case follow it.
- Applications commit their lockfile (`uv.lock`). Libraries declare compatible ranges in
  `pyproject.toml` and test their lowest supported Python version in CI.
- Never commit `.venv/`, `__pycache__/` or tool caches.

## 2. Tooling

- **Ruff** for linting and formatting (`ruff check`, `ruff format --check` in CI). A solid
  starting configuration:

  ```toml
  [tool.ruff]
  line-length = 88

  [tool.ruff.lint]
  select = ["E", "W", "F", "I", "B", "UP", "S", "SIM", "N", "C90", "PT", "G", "RUF"]

  [tool.ruff.lint.per-file-ignores]
  "tests/**" = ["S101"]  # assert is how pytest works

  [tool.ruff.lint.mccabe]
  max-complexity = 10
  ```

- **A type checker** in CI: mypy (strict mode for new code) or pyright. Astral's `ty` is still in
  beta; fine to try, but don't make it the only gate yet.
- **pytest** with pytest-cov; **pre-commit** to run Ruff and gitleaks before each commit.
- **pip-audit** (or Dependabot alerts) for known vulnerabilities.

## 3. Style and idioms

- PEP 8 through the formatter; names per references/naming-and-readability.md (`snake_case`
  functions and variables, `PascalCase` classes, `UPPER_SNAKE_CASE` constants, `_private`).
- f-strings for text; `pathlib` for paths; `with` for resources; `enumerate` instead of index
  counters; `zip(..., strict=True)` when lengths must match.
- Comprehensions for simple transformations, one level deep; a loop when there is logic.
- No mutable default arguments (`def add(item, items=None)`, then create the list inside).
- No wildcard imports; absolute imports; no `global`.
- Scripts guard their entry point with `if __name__ == "__main__":`; libraries declare `__all__`.
- Prefer small functions and modules over large classes; use classes when they model state and
  behaviour together.

## 4. Type hints

- Annotate every public function and method, including the return type.
- Use `X | None` for optional values. Accept abstract types (`Sequence`, `Mapping`, `Iterable`
  from `collections.abc`) and return concrete ones.
- Replace dictionaries of loosely shaped data with dataclasses, `TypedDict` or pydantic models.
- Use `Literal`, `Final`, `Enum`/`StrEnum`, `NewType` for ids, and `Protocol` for structural
  interfaces. Avoid `Any`; when it is unavoidable, contain it at the boundary.

## 5. Errors and logging

references/errors-and-logging.md applies. Python specifics:

- No bare `except:` and never `except ...: pass`; `except Exception` only at boundaries.
- Chain causes: `raise EnrollmentError(f"Could not enroll student {student_id}") from err`.
- `logger = logging.getLogger(__name__)` in each module; configure logging once at the entry point.
- Pass logging arguments lazily (`logger.info("Enrolled student %s", student_id)`), not as
  f-strings; inside `except`, `logger.exception(...)` records the traceback.
- asyncio: prefer `asyncio.TaskGroup`; keep and await every task you create.

## 6. Modelling data

- pydantic models (and pydantic-settings for configuration) at I/O boundaries, where data must be
  parsed and validated.
- Frozen dataclasses (`@dataclass(frozen=True, slots=True)`) for internal value objects.
- Enums instead of magic strings.

## 7. Security specifics

- `secrets` for tokens and random identifiers, never `random`.
- No `eval`, `exec`, `pickle`, `marshal` or `shelve` on untrusted data; `yaml.safe_load`;
  `defusedxml` for XML.
- `subprocess.run([...], check=True)` with an argument list, never `shell=True` with input.
- Database access uses driver parameters (`cursor.execute("SELECT ... WHERE id = %s", (student_id,))`
  with psycopg), never f-strings or `%` formatting into SQL.
- HTTP calls always set a timeout (`requests` has none by default; `httpx` defaults to five
  seconds).
- Ruff's `S` rules (from Bandit) catch many of these automatically.

## 8. Testing

- pytest with small fixtures at the narrowest sensible scope, `@pytest.mark.parametrize` for
  tables of cases, `tmp_path` for files.
- Inject clocks, or freeze time with `time-machine` or `freezegun`; use `monkeypatch` sparingly.
- Hypothesis for property-based tests of parsers, serialisers and calculations; factory_boy for
  test data.
- Run with `--strict-markers`; consider `-W error` in CI so warnings surface.

## 9. Layout and packaging

```text
pyproject.toml
uv.lock
src/brightpath/__init__.py
src/brightpath/students/
tests/students/test_enrollment.py
```

- The `src/` layout stops tests from accidentally importing the working directory instead of the
  installed package.
- Expose command-line tools through `[project.scripts]` entry points, with `argparse` or a CLI
  library.
- Strip notebook outputs before committing (nbstripout) and move reusable notebook code into
  modules.

## 10. Checklist

- [ ] Supported Python pinned; dependencies locked; `.venv` not committed
- [ ] `ruff check`, `ruff format --check` and the type checker are clean
- [ ] Public functions fully annotated; no untyped dictionary soup
- [ ] No bare or silent `except`; causes chained; logging lazy and safe
- [ ] No `eval`, `pickle`, `shell=True` or string-built SQL; timeouts on HTTP calls
- [ ] pytest suite passes, with parametrised edge cases
