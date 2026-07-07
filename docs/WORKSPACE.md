# OOC Workspace Guide

## Purpose

The repository is both a content library and a quality gate. Each story lives in its own directory under `library/projects/<slug>/`. The `_template` package is the canonical starting point.

## Creation modes

- `FULL PACKAGE`: produce every standard module.
- `MODULE ONLY`: create only named modules.
- `EXPANSION`: add content without silently changing approved canon.
- `CONVERSION`: adapt existing material into the OOC package model.
- `QA AND REPAIR`: test and correct an existing package.

## Project lifecycle

1. **Interpret**: record requirements, assumptions, and optional missing inputs.
2. **Architect**: define the story engine, conflict, user role, world rules, statistics, progression, and endings.
3. **Create**: write only requested modules and preserve private information boundaries.
4. **Test**: validate agency, continuity, open-world viability, statistics, ending logic, limits, rating, and replay value.
5. **Repair**: fix contradictions, railroading, empty choices, inactive statistics, impossible endings, weak hooks, and broken limits.

## Package contract

Every project requires `project.json` and a `modules/` directory. Full packages use the module paths declared in `project.json`.

Limited fields default to:

- Story Description: 2,000 characters
- Prologue: 2,000 characters
- Opening Scene: 2,000 characters
- Play Guide: 1,000 characters
- Three Response Suggestions: 400 characters each
- Statistics Section: 1,000 characters total when represented as app-ready prose

Character counts include spaces, punctuation, and line breaks.

## Narrative quality gates

- Use `{{user}}` consistently.
- Do not decide `{{user}}`'s thoughts, dialogue, feelings, morality, or actions.
- Support freeform, diplomatic, deceptive, peaceful, reckless, and strategic approaches.
- Keep a clear central conflict, milestones, climax conditions, and endings.
- Give important characters independent motives, memories, boundaries, and distinct voices.
- Make relationships respond to observable behavior.
- Use exactly seven meaningful statistics unless a project explicitly overrides the rule; one must be Money.
- Keep hidden information in the private continuity ledger until discovered.
- Define trackable endings, including at least one attainable without every secret.
- Preserve approved canon and record revisions instead of changing it silently.

## CLI

### Create a project

```bash
python tools/ooc.py new crimson-orbit --title "Crimson Orbit" --genre "SCI-FI"
```

### Validate content

```bash
python tools/ooc.py validate library --strict
```

Strict mode promotes narrative warnings, such as inconsistent player placeholders or forced-player phrasing, into validation failures.

### Rebuild or verify the index

```bash
python tools/ooc.py index library
python tools/ooc.py index library --check
```

### Produce machine-readable QA

```bash
python tools/ooc.py qa library > qa-report.json
```

## Automation

`validate.yml` runs tests, strict validation, and index freshness checks on pushes and pull requests.

`rebuild-index.yml` detects project changes on `main`, rebuilds the catalog, and opens or refreshes an automation pull request when `library/index.json` changes.

## Continuity handling

The private continuity ledger separates confirmed canon, user-approved details, character and relationship states, statistics, secrets, public knowledge, timeline, location states, unresolved threads, ending flags, and prohibited contradictions.

When new instructions conflict with canon:

1. Identify the contradiction.
2. Apply the newest explicit instruction.
3. Record the revision.
4. Update affected modules.
5. Check for secondary continuity damage.
