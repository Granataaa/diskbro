---
name: add-backend-endpoint
description: Steps to add a backend endpoint, from the API contract through schema, repository, service and router to its tests. Load whenever adding or changing an endpoint of the FastAPI backend.
---

# Add a backend endpoint

What belongs in each layer is in "Backend layers" of
[`architecture.md`](../../docs/architecture.md): read it first.

## 1. Contract

The endpoint follows its section and the "Conventions" of the
[API contract](../../../docs/api-contract.md). If the section is missing or must change, edit it
before the code, in the same PR, with its new errors in the "Fixed `detail` texts" table.

## 2. Files

Extend the modules that exist; otherwise create, in this order. A route goes in the router whose
prefix starts its URL: `/users/me/ratings` in `api/users.py`, but its schema and query in the
`rating.py` files.

| File | Notes |
|---|---|
| `backend/models/<entity>.py` | Only for a new table: import it in `models/__init__.py`, and add a `create_<entity>` fixture to `tests/conftest.py`, tested in `tests/test_fixtures.py` |
| `backend/schemas/<entity>.py` | A paginated list uses `PageParams` and `Page` from `pagination.py` |
| `backend/repositories/<entity>.py` | |
| `backend/services/<feature>.py` | Only with a business rule |
| `backend/api/<feature>.py` | The return type is the response schema |

Examples to copy:

- With a service, a login and errors: the ratings, `rating.py` and `ratings.py` in these folders.
- Without a service: `read_album` and, for a paginated list, `read_albums` in
  `backend/api/albums.py`.

## 3. Wiring

Include a new router in `backend/main.py` with `prefix="/api"`, before `serve_frontend`. The
router's own prefix leaves out `/api`.

## 4. Mistakes to avoid

- **Integer too large for SQLite**, in the path, query or body: the query raises `OverflowError`, a
  500. Limit a body's integer in the schema. For an id or an exact value, catch the error in the
  repository and return nothing, as `get_album` and `find_albums` do. Not for a range, such as
  `year_from` and `year_to` in the rankings: every album can be inside it. Limit its values to
  SQLite's smallest and largest integer (`-2**63` and `2**63 - 1`) before the query, so they compare
  like any other number. For a large `page`, return before the query when the offset is past the
  total, as `find_albums` does: `total` must stay right.
- **`NaN`, `1e400` or half a surrogate pair (`"\ud800"`) in a JSON body**: Python accepts them, then
  the 422 that repeats them crashes into a 500. A request body inherits `RequestBody`
  (`backend/schemas/request_body.py`), not `BaseModel`: it refuses them.
- **Check, then save**: two requests at the same moment both pass the check. Let the database
  decide: a constraint and `IntegrityError` on a new table (`register_user`), or the check and the
  write in one statement. That is `ON CONFLICT` (`save_rating`) only if the table has a unique key
  on the checked columns; for an existing table without one, such as `albums`, it is
  `INSERT ... SELECT ... WHERE NOT EXISTS`. A constraint added to an existing table never reaches
  the databases that already have it, because `create_tables` only creates missing tables.
- **Timestamps**: SQLite returns them without a time zone. Set UTC in the response schema with
  `replace(tzinfo=UTC)`, or the `Z` is missing; `astimezone` would read them as local time.

## 5. Tests

In `tests/test_<feature>.py`, through `client`, following the
[`write-unit-tests`](../write-unit-tests/SKILL.md) skill (to log in, use the file's `log_in` or
copy the one in `tests/test_ratings.py`):

- the whole body of each success;
- each error in the endpoint's section, with its status and `detail`;
- each mistake above that the endpoint could make.

Leave out the tests that the issue marks as "Hand-written", as that skill says.

## Done when

- Each line of the endpoint's section in the contract matches the code and has a test, unless that
  test was left for a student.
- The checks that `AGENTS.md` asks for pass, except coverage when `write-unit-tests` allows it.
