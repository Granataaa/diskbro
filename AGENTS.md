# diskbro

Web app to discover, catalogue and rate music albums, with data imported from Discogs.
Backend: FastAPI, SQLAlchemy 2 and SQLite (`backend/`), tests with pytest (`tests/`);
frontend: React + TypeScript + Tailwind (Vite); end-to-end (E2E) tests with Playwright and
pytest-bdd (`e2e/`).
Python 3.13, managed with uv. The frontend is in `frontend/`, managed with npm; its Node version is
in `.node-version`.

## Commands

```sh
uv sync                                            # install dependencies
uv run uvicorn backend.main:create_app --factory   # run the API
uv run pytest                                      # tests with coverage, fails under 90%
uv run ruff check . && uv run ruff format --check . && uv run ty check   # lint, format, types
```

Frontend, from `frontend/`:

```sh
npm ci                 # install dependencies
npm run dev            # run the app; a 502 on `/api` means the API is not running
npm test               # tests with coverage, fails under 90%
npm run lint           # lint, warnings fail
npm run format:check   # formatting, changes nothing
npm run format         # apply the formatting
npm run typecheck      # types only
npm run build          # type check and build
```

End-to-end (E2E) tests, from the repo root. They use the build in `frontend/dist`: run
`npm run build` in `frontend/` first, and again after each frontend change. On Linux add
`--with-deps` to the browser install. Add `--browser chromium` to the tests for only one browser.

```sh
uv run playwright install chromium webkit   # once, and when Playwright is updated
uv run pytest e2e --no-cov                  # every scenario in both browsers
```

Before pushing, run the backend tests, lint, format and type checks, and the frontend tests, lint,
format and type checks, and build. Before pushing a change to the frontend or the API, run the E2E
tests too. CI runs all of these, E2E tests included, on every pull request.

## Hard rules

- Never switch off a check in the code (`# noqa`, `type: ignore`, `ty: ignore`, `eslint-disable`,
  `/* eslint … */`, `@ts-ignore`, `@ts-expect-error`, `@ts-nocheck`, `prettier-ignore`): fix the
  code instead. An ESLint rule that is wrong for the project is changed in
  `frontend/eslint.config.js`.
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
- [Seed data](docs/seed-data.md) — read before running the Discogs import, changing the album list,
  reading the seed file, resetting the local database, or starting several server processes.
- [Onboarding](.agents/docs/onboarding.md) — read when adding a doc, skill or rule.

## Plans

Save each task's planning files in `.agents/plans/<issue>-<slug>/` (gitignored).
