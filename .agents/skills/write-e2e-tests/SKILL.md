---
name: write-e2e-tests
description: Steps to add an end-to-end (E2E) scenario with Playwright and pytest-bdd, from the feature file through step functions and Page Objects to its data, and how to run and investigate it. Load whenever creating, editing or reviewing E2E scenarios, steps or Page Objects.
---

# Write E2E tests

File places, Page Objects, locators, step texts and isolation are in "E2E tests" of
[`conventions.md`](../../docs/conventions.md): read it first. The browser install, the frontend
build and the full run are in "Commands" of [`AGENTS.md`](../../../AGENTS.md).

## 1. Before writing: hand-written tests

Students must write some tests themselves.

- If the issue marks tests as "Hand-written", do not write them, neither their `.feature` text, nor
  their steps, nor the Page Object code that only they need. Tell the user that you left them out,
  and that the student must put a `hand-written` comment above each one. Once the student has
  written theirs, you may review them and add the scenarios still missing. Change a scenario with
  that comment only if the user asks.
- If an issue that adds E2E scenarios has no such mark, ask the user, before writing any scenario,
  whether a student must write some of them by hand.

## 2. Add a scenario

1. The scenario, in the `.feature` file.
2. Its step functions. Reuse the shared steps of `e2e/conftest.py`.
3. The Page Object, with what the steps need.

Example to copy, by what the scenario needs:

| Scenario | Copy |
|---|---|
| Needs a logged-in user, or opens the page of a seed album directly | The rating scenario: `e2e/features/rating.feature`, `e2e/test_rating.py`, `e2e/pages/album_page.py` |
| A visitor who is not logged in | The catalogue scenario: `e2e/features/catalogue.feature`, `e2e/test_catalogue.py`, `e2e/pages/catalogue_page.py` |

The rating scenario does not fit:

- registration and login scenarios: they use the real forms, not the shared login step;
- a scenario that reaches the album through the pages, such as by searching for it: it clicks the
  link, and does not open the page by id.

## 3. Data

Create through the app's API the data that must only exist (a user, a login, a rating). Do through
the pages, as a user would, what the scenario tests.

- **Logged-in user**: `Given a user is logged in`, before the first step that opens a page: a page
  that is already open switches to the logged-in state by itself, and `/login` goes to another page.
  The user is always `alice`: a scenario that needs another name, or a second user, extends the
  step.
- **Id of a seed album**: the `find_album_id` fixture, called with the exact title and artist.
- **API call as that user**: `page.request` does not send the token by itself, and the API answers
  `401` without it. Get it from the `access_token` fixture, which the login step sets:

  ```python
  response = page.request.put(
      f"/api/albums/{find_album_id('1989', 'Taylor Swift')}/rating",
      data={"score": 3.5},
      headers={"Authorization": f"Bearer {access_token}"},
  )
  expect(response).to_be_ok()
  ```

## 4. Mistake to avoid

After an action that saves something through a page, check its result on that page before opening
another one: opening a page can cancel a request that is still running.

## 5. Run and investigate

One scenario:

```sh
uv run pytest e2e --no-cov --browser chromium -k sees_the_rating_stars
```

`-k` takes a part of the test name, which pytest-bdd makes from the scenario title: lowercase, with
underscores for spaces and no punctuation (`logged-in` becomes `loggedin`).

When it fails, the pytest output has the failed check or action, and only sometimes the content of
the page. To see the page and the actions before the failure, add `--tracing retain-on-failure` to
the same command, then:

```sh
uv run playwright trace open test-results/<test folder>/trace.zip
uv run playwright trace actions                          # numbered list of the actions
uv run playwright trace snapshot <number> --phase after  # the page after one of them
uv run playwright trace close                            # remove the extracted files
```

When a scenario fails in CI, its trace is in the `playwright-traces` artifact: at the bottom of the
run's Summary page on GitHub, or downloaded with the command below. The run id is in the link that
`gh pr checks <number>` prints for `E2E tests`. Then use the commands above with
`test-results/ci/<test folder>/trace.zip`. The next local E2E run deletes `test-results/`. There is
no artifact when the run stopped before a page was opened (for example, the app did not start): the
error is then in the job log.

```sh
rm -rf test-results/ci && gh run download <run id> -n playwright-traces -D test-results/ci
```

For a person, `--headed --slowmo 500` shows the browser while the scenario runs, and
`uv run playwright show-trace <trace.zip>` opens the trace in a window.

## Done when

- Each new scenario was seen to fail with the behaviour broken in the code, and the code was
  restored. Build the frontend again after breaking its code and after restoring it.
- The checks that `AGENTS.md` asks for pass, and so do the E2E tests in both browsers.
- The user was told which tests were left for a student.
