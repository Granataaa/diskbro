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
- Backend layers, plain functions unless they hold state (`LoginLimiter`,
  `TextIndex`, `ModelLoader`):
  - Router, `backend/api/`: HTTP only; calls a service and turns its exceptions into
    `HTTPException`. A plain read with no business rule, such as `get_current_user` finding the
    user, calls the repository directly. Only the health check runs its own SQL, to test the
    database connection.
  - Schema, `backend/schemas/`: request and response shapes, input rules.
  - Service, `backend/services/`: business rules; commits; raises its own exceptions, knows nothing
    of HTTP.
  - Repository, `backend/repositories/`: queries; takes the `Session` first; may `flush`, never
    commits.
  - Exception: the average rating, with its rounding, is calculated on the `Album` model
    (`backend/models/album.py`), so that every query that loads an album has it.
- The search by `q` and the A→Z order of titles and labels ignore capitals and accents with
  `search_key` (`backend/text.py`), also available in SQL as `func.search_key`. Exact filters and
  the duplicate check of `POST /api/albums` (#19) do not use it: they follow the
  [API contract](../../docs/api-contract.md), which does not ignore accents there.
- Login gives a JWT signed with HS256, valid for 7 days and not stored by the backend. The frontend
  keeps it in `localStorage`, and all open tabs log in and out together.
- `DISKBRO_SECRET_KEY` (optional, at least 32 bytes) signs the tokens. Without it each start makes a
  random key, so a restart, `uvicorn --reload` included, logs everyone out. Set it when running
  several server processes, and change it with every new database: user ids restart from 1, so an
  old token would log in as someone else. On a database with no albums, or at the first start
  after an update that adds a table, several processes must not start together: see
  [Seed data](../../docs/seed-data.md#loading-into-the-database).
- Passwords are normalised to Unicode NFC, then hashed with Argon2, through `pwdlib`.
- Failed logins are counted in memory, separately in each server process. The count is per user, not
  per client, so anyone who knows a username can lock its owner out of logging in by repeating wrong
  passwords. We accept this for this project.
- Similar albums (`backend/services/similar_albums.py`) use ChromaDB, which runs inside the app, no
  separate server:
  - Its data is only in memory and is calculated again after each start: SQLite is the only saved
    copy. The Docker volume (#32) therefore needs only SQLite.
  - It holds one entry per different text, not per album: with many identical entries, ChromaDB
    leaves some out of its answers.
  - The text of an album is its genres and its decade, built only in `describe_album`.
- The language model that compares the texts is `all-MiniLM-L6-v2` (`backend/similarity_model.py`):
  - The app downloads it in the background at the first start and keeps it in
    `~/.cache/chroma/onnx_models`. `uv run python -m backend.similarity_model` saves it by hand.
  - Without it only the similar albums answer 503, and a later request tries the download again.
  - The Docker image (#31) must contain the model, in the cache folder of the user that runs the
    app.
  - `tokenizers` stays below 1.0, because ChromaDB 1.5.9 breaks with 1.0.
- Discogs data is imported locally with a script and committed as JSON (see
  [Seed data](../../docs/seed-data.md)); the app loads it into SQLite at startup when the
  database has no albums. The Discogs token stays in `.env` as `DISKBRO_DISCOGS_TOKEN`, never in
  code or CI.
