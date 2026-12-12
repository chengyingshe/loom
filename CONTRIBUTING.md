# Contributing to LOOM

Thank you for helping build LOOM. Please read the Code of Conduct and Security
Policy before contributing.

## Development

LOOM targets Python 3.11+. Install the development environment with:

```bash
uv sync --extra dev
uv run ruff check .
uv run pyright
uv run pytest -x -q
```

Examples are executable API specifications and must remain runnable without API
keys through `ScriptedModel`. Do not change `src/loom/` from the Examples +
Engineering lane; cross-lane API questions belong in `coordination/REQUESTS.md`.

## Pull requests

Keep changes focused, explain behavior and tests, and add or update documentation.
Every change must preserve the security properties: no credentials in source,
logs, fixtures, journals, or commit messages. CI must pass before review.

## Commit messages

Use English conventional commits, for example `docs: add quickstart scaffold`.
