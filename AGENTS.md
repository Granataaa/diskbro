# diskbro

Web app to discover, catalogue and rate music albums, with data imported from Discogs.
Backend: FastAPI, SQLAlchemy 2 and SQLite (`backend/`), tests with pytest (`tests/`);
frontend: React + TypeScript + Tailwind (Vite).
Python 3.13, managed with uv.

## Commands

```sh
uv sync                                            # install dependencies
uv run uvicorn backend.main:create_app --factory   # run the API
uv run pytest                                      # tests with coverage, fails under 90%
uv run ruff check . && uv run ruff format --check . && uv run ty check   # lint, format, types
```

Run the tests, lint, format and type checks before pushing: CI runs the same on every pull request.

## Hard rules

- Never `# noqa`, `type: ignore` or `ty: ignore`: fix the code instead.
- Never call the real Discogs API in tests: always mock it.
- Everything in English: code, comments, docs, commits, PRs.
- Never commit to `main`: every change goes through a branch and a PR reviewed by the other team
  member.

## Docs

- [Workflow](.agents/docs/workflow.md) — read before starting a task, or before any branch,
  commit or PR.
- [Architecture](.agents/docs/architecture.md) — read before adding a dependency, a service, or
  frontend code.
- [Conventions](.agents/docs/conventions.md) — read before writing or reviewing code or tests.
- [API contract](docs/api-contract.md) — read before adding or changing an endpoint, or the
  frontend code that calls one.
- [Onboarding](.agents/docs/onboarding.md) — read when adding a doc, skill or rule.

## Plans

Save each task's planning files in `.agents/plans/<issue>-<slug>/` (gitignored).
