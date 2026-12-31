---
name: write-unit-tests
description: Unit test guidelines for the pytest and Vitest suites, covering Arrange-Act-Assert, parametrization, mocks and spies. Load whenever creating, editing or reviewing unit tests, or when coverage falls below 90%.
---

# Write unit tests

Test names, `# Arrange` comments and shared fixtures are in
[`.agents/docs/conventions.md`](../../docs/conventions.md): read it first.

## Before writing: hand-written tests

Students must write some tests themselves. If the issue marks tests as "Hand-written", do not write
them, nor the fixtures that only they need, even if coverage stays below 90% without them. Tell the
user that you left them out, and that the student must put a `hand-written` comment above each one.
Once the student has written theirs, you may review them and add the tests still missing. Change a
test with that comment only if the user asks.

## Choose the cases

- Test what the caller sees (return value, response, saved row, page text), never private helpers.
- Take expected values from the issue or the API contract and write them out; never compute them
  with the logic under test.
- Cover both sides of every limit, empty and null values, and each error.
- Coverage is a floor: never add a test only to run lines.

## Arrange-Act-Assert

- One Act per test; a second behaviour is a second test. Several calls are one Act only when their
  sequence is the behaviour, e.g. the 11th login attempt is refused.
- Arrange sets by name every value that the Assert relies on, and nothing irrelevant.
- `pytest.raises` goes in Act, the checks on the caught error in Assert.
- No `if` around an assertion.
- Frontend tests separate the three parts with blank lines, without comments.

## Parametrize

Use `@pytest.mark.parametrize` or `it.each` when only the data changes between cases.

- Write separate tests when the Act or the Assert differs: accepted and rejected values are two
  tests.
- Each case must be able to catch a bug that the others miss.
- Add `ids` when a value does not explain itself, e.g. `"B!" + "a" * 62` → `64 characters`.

## Real code, mock or spy

| Use | When |
|---|---|
| Real code (default) | Our own code and the database, through the shared fixtures |
| Mock (`mocker.patch`, `vi.fn`) | Network, clock, sleep, randomness, or a failure that is hard to cause |
| Spy (`mocker.spy`, `vi.spyOn`) | The real code must run, and the requirement is the call itself, which the result does not show, e.g. a second read comes from the cache |

- Patch the name where it is used, not where it is defined:
  `backend.services.auth.hash_password`, not `backend.services.passwords.hash_password`.
- Assert on calls only when the call is the behaviour, e.g. the request sent to Discogs; otherwise
  assert on the result.
- In the frontend replace `fetch` with `vi.stubGlobal`, never `apiRequest`. Vitest restores stubs
  and spies after each test.
- Frontend clock: `vi.useFakeTimers({ shouldAdvanceTime: true })`, or the `findBy…` queries never
  end. Vitest does not restore it: call `vi.useRealTimers()` in `afterEach`.
- A frontend test that a button keeps the focus during a request delays the answer and also checks
  `toBeEnabled()` before it arrives: jsdom does not always take the focus from a `disabled` button.

## Done when

- Each new test, every case of a parametrized one, and any existing test whose worth is in doubt was
  seen to fail with the behaviour broken in the code, and the code was restored. When earlier tests
  in the file can change the result (e.g. focus, clock), it was seen to fail both alone and in a run
  of its whole file.
- To run one file, use `npx vitest run <file>` or `uv run pytest <file> --no-cov`: `npm test` and
  plain `uv run pytest` fail on the coverage limit.
- The test, lint, format and type checks in `AGENTS.md` pass for each side touched. Only coverage may
  fail, and only because of the tests left for a student.
- The user was told which tests were left for a student.
