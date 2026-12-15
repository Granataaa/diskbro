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
- Tests that need data use the shared fixtures in `tests/conftest.py`: `session_factory` to open
  database sessions, and `create_album` to save fake albums, with any field given by name, e.g.
  `create_album(year=1959)`. Tests of the `Album` model itself build `Album(...)` directly.
- Mocks and spies use `mocker` from `pytest-mock` (`mocker.patch`, `mocker.spy`), with no custom
  helper. `monkeypatch` is for environment variables and the working directory.
