<!-- TEMPLATE: Replace every {{PLACEHOLDER}}, delete sections that don't apply, then delete every TEMPLATE comment. -->
# {{PROJECT_NAME}}

{{ONE_SENTENCE_SAYING_WHAT_IT_IS_AND_WHO_IT_IS_FOR}}

[![CI](https://github.com/{{OWNER}}/{{REPO}}/actions/workflows/ci.yml/badge.svg)](https://github.com/{{OWNER}}/{{REPO}}/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/{{OWNER}}/{{REPO}})](LICENSE)

<!-- TEMPLATE: Show it working: a screenshot, a short GIF, or sample output. -->
![{{PROJECT_NAME}} in action](docs/images/{{SCREENSHOT_FILE}})

## Why

{{THE_PROBLEM_IT_SOLVES_IN_TWO_OR_THREE_SENTENCES}}

## Features

- {{FEATURE}}

## Quick start

Prerequisites: {{PREREQUISITES}}

```bash
git clone https://github.com/{{OWNER}}/{{REPO}}.git
cd {{REPO}}
cp .env.example .env   # then fill in the values
{{RUN_COMMAND}}
```

Then {{WHAT_TO_OPEN_OR_TRY_FIRST}}.

## Configuration

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `{{ENV_VAR}}` | {{YES_OR_NO}} | {{DEFAULT}} | {{DESCRIPTION}} |

## Running the tests

```bash
{{TEST_COMMAND}}
```

## Architecture

{{ONE_PARAGRAPH_OVERVIEW}}

```mermaid
flowchart LR
    client[Client] --> app[{{PROJECT_NAME}}]
    app --> db[(Database)]
```

Key decisions and their trade-offs are recorded in [docs/adr](docs/adr).

## Tech stack

| Area | Choice | Why |
| --- | --- | --- |
| {{AREA}} | {{CHOICE}} | {{REASON}} |

## Project structure

```text
{{TOP_LEVEL_FOLDERS_AND_WHAT_THEY_HOLD}}
```

## Status and roadmap

{{CURRENT_STATUS}}

- [ ] {{NEXT_STEP}}

## What I learned

<!-- TEMPLATE: Optional, for portfolio projects: two or three honest lessons and what you would do differently. -->
{{LESSONS}}

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). Please report security
issues privately as described in [SECURITY.md](SECURITY.md).

## License

[{{LICENSE_NAME}}](LICENSE) © {{YEAR}} {{AUTHOR}}
