# Conventions

## Code

- Every module and every non-test function has a docstring, one line when it fits.
- Settings are environment variables prefixed `DISKBRO_`, declared in `backend/config.py`.

## Tests

- Name tests `test_<subject>_<expected result>[_when_<condition>]`, e.g.
  `test_health_reports_ok_when_database_is_reachable`.
- Split each test body with `# Arrange`, `# Act`, `# Assert` comments (omit an empty section).
- HTTP tests use the `client` fixture from `tests/conftest.py`: an app on a temporary SQLite
  database, never the real `diskbro.db`.
