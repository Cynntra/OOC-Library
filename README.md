# OOC Library

A structured content workspace for **OOC: The Playable Anime** projects.

This repository stores reusable project packages, validates app field limits and narrative-system requirements, maintains a generated library index, and provides automation for pull-request quality checks.

## Quick start

```bash
make test
make validate
python tools/ooc.py new my-story --title "My Story"
make index
```

## Repository map

```text
library/projects/        Story packages and the canonical project template
library/index.json       Generated catalog of non-template projects
schemas/                 Machine-readable content contracts
tools/ooc.py             Workspace CLI for create, validate, index, and QA tasks
tests/                   Standard-library test suite
docs/WORKSPACE.md        Content model, workflow, and maintenance guide
.github/workflows/       Validation and index-maintenance automation
```

## Quality contract

Every project should preserve `{{user}}` agency, support freeform actions, keep hidden information private, use seven functional statistics including Money, track relationship consequences, and expose attainable ending conditions. Limited fields are counted with spaces, punctuation, and line breaks included.

## Common commands

| Command | Purpose |
|---|---|
| `make test` | Run automated tests |
| `make validate` | Validate every project in strict mode |
| `make index` | Rebuild `library/index.json` |
| `make check` | Run tests, validation, and index freshness checks |
| `python tools/ooc.py qa library` | Emit a JSON QA report |

See [docs/WORKSPACE.md](docs/WORKSPACE.md) for the full operating model.
