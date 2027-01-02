# Conventions

## Docs

- When a change makes a doc statement false or incomplete, fix it in the same PR.

## Code

- A rule duplicated in the backend and the frontend (e.g. an input rule) names the other copy in a
  comment on both sides and says to change them together.

## Python code

- Every module and every non-test function has a docstring, one line when it fits.
- Settings are environment variables prefixed `DISKBRO_`, declared in `backend/config.py`.
- A query that needs a model's fields selects the model itself, with any extra values beside it
  (`select(Album, total)`): do not add a class that copies its fields.
- A route that requires a login declares `user: CurrentUserDep`, from `backend/api/dependencies.py`.
- Adding or changing an endpoint: the
  [`add-backend-endpoint`](../skills/add-backend-endpoint/SKILL.md) skill.

## Tests

- How to choose the cases, parametrize, and use mocks and spies, in both the backend and the
  frontend tests: the [`write-unit-tests`](../skills/write-unit-tests/SKILL.md) skill.

## Python tests

- Name tests `test_<subject>_<expected result>[_when_<condition>]`, e.g.
  `test_health_reports_ok_when_database_is_reachable`.
- Split each test body with `# Arrange`, `# Act`, `# Assert` comments (omit an empty section).
- HTTP tests use the `client` fixture from `tests/conftest.py`: an app on a temporary SQLite
  database, never the real `diskbro.db`. Its catalogue starts empty, because it does not load the
  seed data. It has no frontend build: tests that need one go in `tests/test_frontend.py`, which
  has its own fixtures.
- Tests that need data use the shared fixtures in `tests/conftest.py`: `session_factory` to open
  database sessions, and `create_album` to save fake albums, with any field given by name, e.g.
  `create_album(year=1959)`. `create_user` does the same for users, whose password is the
  `user_password` fixture, so a test can log in as them. `create_rating` does the same for ratings,
  each of a new album by a new user unless `album_id` or `user_id` is given. Tests of a model itself
  build it directly, e.g. `Album(...)`.
- Tests that involve Discogs use the `discogs` and `sleep` fixtures from `tests/conftest.py`, so
  that no test reaches the real API or really waits.
- Every unit test gets a fake language model through the autouse fixture `similarity_model`, so that
  starting an app never loads or downloads the real one. The marker `real_similarity_model` turns
  the fake off. Only one test uses the real model file
  (`test_similar_albums_put_the_same_genre_first_with_the_real_model`), and it downloads the model
  when it is not saved.
- Mocks and spies use `mocker` from `pytest-mock` (`mocker.patch`, `mocker.spy`), with no custom
  helper. `monkeypatch` is for environment variables and the working directory.
- Never name a parameter or fixture of a unit test `page`, `context`, `new_context`, `browser`,
  `browser_type` or `browser_name`: `pytest-playwright` would run the test once per browser.

## Frontend

- All API calls go through `apiRequest` in `frontend/src/api/client.ts`.
- Pages load data with TanStack Query.
- A page that requires a login goes inside `RequireLogin` in `App.tsx`. The login state comes from
  `useIsLoggedIn` and `useCurrentUser`. A component that keeps something of the user in its state
  uses `useToken` in its `key`, to start again when the user changes.
- Query keys of the logged-in user's own data start with `["users", "me"]`: `App.tsx` drops them at
  logout.
- Forms send with `useSubmit` (`frontend/src/hooks/useSubmit.ts`), not with TanStack Query's
  `useMutation`.
- Code meant for more than one feature goes in a shared folder (`src/hooks/`, `src/components/`,
  `src/utils/`), never in a feature folder such as `src/auth/`. When a second feature needs a
  function from a page or feature folder, move it to a shared folder: do not copy it.
- When a component in `src/components/` almost fits, extend it: do not write a second one with the
  same markup.
- Before using a static Web API method, check on MDN that every browser in `browserslist`
  (`frontend/package.json`) has it: lint cannot see static methods.
- Add a doc comment only when the name and types don't say enough.
- Tests sit beside the file they test and never call a real server.
- Tests of a page that render the whole app use the helpers in `frontend/tests/pageHelpers.tsx`
  (`createStubApi` for the API answers, `renderApp`, and others for the menus, buttons and clock):
  do not copy them. A helper that a second of these files needs moves there. `createStubApi` chooses
  the answer by address only: a test that depends on the method, body or token of a request needs
  its own stub.
- Test names are plain sentences, e.g. `returns undefined for a 204`.

## E2E tests

- Scenarios go in `e2e/features/<feature>.feature`, their steps in `e2e/test_<feature>.py`, which
  loads the file with `scenarios(...)`: a `.feature` file that no module loads never runs, and
  nothing warns about it. Steps and fixtures used by several features go in `e2e/conftest.py`.
- Page Objects go in `e2e/pages/`, one class per file (`catalogue_page.py`), each extending
  `BasePage`, which has what every page shares. Each has its own `open` method, which calls
  `open_path` with the relative address and takes the values the address needs, such as an album id.
  Steps get a Page Object from a fixture, such as `catalogue_page`.
- Locators and page actions go in Page Objects, checks (`expect`) in the steps. A Page Object gets a
  locator or action only when a scenario uses it.
- Locators go by role, label or text, never by CSS selector. An element with no usable role, label
  or text gets better accessibility in the frontend (for example, a label), never a test id.
- A name given to a locator matches in part and without regard to case: `"Password"` also finds
  "Confirm password". Use `exact=True` when the full name is known, and search inside a region when
  the same name appears twice:
  `page.get_by_role("main").get_by_role("link", name="Register", exact=True)`.
- A step's text says exactly what the step checks, limits included: one that sees only the first
  page of a list says "is on the first page of the catalogue", not "is in the catalogue".
- The rules on test names and `# Arrange` / `# Act` / `# Assert` in "Python tests" do not apply:
  pytest-bdd makes the test functions. Step functions have a docstring, like all others.
- Each scenario, in each browser, starts with a new app that holds only the seed data and no users,
  and with a logged-out browser. Relative addresses open that app: `open_path("/")` in a Page
  Object, `page.request` for its API.
- Other sites are blocked, so covers show the `No cover` drawing. Pages must come from `page`,
  `context` or `new_context`: one made from `browser` directly is not blocked. Other programs on
  this computer are not blocked: use only relative addresses, such as `/login`, or a test could
  change the developer's own database.
- The tests use the build in `frontend/dist` and do not notice an old one: build again after a
  frontend change, or they test old code.
- A new setting with a path inside the project (such as a data folder) gets a temporary value in the
  `app_url` fixture, or the tests would use the developer's files.
- The steps to add a scenario, its data, a logged-in user, and how to run one scenario and
  investigate a failure: the [`write-e2e-tests`](../skills/write-e2e-tests/SKILL.md) skill.
