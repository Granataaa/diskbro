# Architecture

- Frontend: React + TypeScript + Tailwind CSS, built with Vite. React Router for pages, TanStack
  Query for loading data.
- Two TypeScript versions are installed. `tsc` is version 7 and checks the project. The package
  named `typescript` is version 6, only for tools that cannot use 7 yet (`typescript-eslint`, #6).
  The version 7 package is not named `@typescript/native` because `typescript-eslint` uses that
  name ([typescript-eslint
  #13294](https://github.com/typescript-eslint/typescript-eslint/issues/13294)). Remove version 6
  once `typescript-eslint` supports the TypeScript 7 release in use.
- In production FastAPI serves the built React app (same origin, no CORS); in development the Vite
  dev server proxies `/api` to FastAPI.
- FastAPI looks for the build in `frontend/dist` (`DISKBRO_FRONTEND_DIR`) only at startup: restart
  it after the first build. Without a build, only the API runs.
- Every API route lives under `/api`. `/api`, `/assets` (build files) and FastAPI's `/docs`,
  `/redoc` and `/openapi.json` can never be page addresses.
- ChromaDB runs embedded in the app, no separate server.
- Discogs data is imported locally with a script and committed as JSON (see
  [Seed data](../../docs/seed-data.md)); the app loads it into SQLite at startup. The Discogs token
  stays in `.env` as `DISKBRO_DISCOGS_TOKEN`, never in code or CI.
