# Architecture

- Frontend: React + TypeScript + Tailwind CSS, built with Vite.
- In production FastAPI serves the built React app (same origin, no CORS); in development the Vite
  dev server proxies `/api` to FastAPI.
- Every API route lives under `/api`.
- ChromaDB runs embedded in the app, no separate server.
- Discogs data is imported locally with a script and committed as JSON; the app loads it into
  SQLite at startup. The Discogs token stays in `.env`, never in code or CI.
