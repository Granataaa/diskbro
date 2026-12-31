import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AlbumDetail } from "../api/albums";
import { App } from "../App";
import { startSession } from "../auth/session";

const TITLES: Record<string, string> = { "1": "Kind of Blue", "2": "Abbey Road" };

const RATING = "/api/albums/1/rating";
const LOGIN_LINK = "Log in to rate this album";
const GENERAL_ERROR = "Something went wrong, please try again";

const ALL_NAMES = [
  "0.5 stars",
  "1 star",
  "1.5 stars",
  "2 stars",
  "2.5 stars",
  "3 stars",
  "3.5 stars",
  "4 stars",
  "4.5 stars",
  "5 stars",
];

function json(body: unknown, status = 200) {
  return Response.json(body, { status });
}

/**
 * An in-memory server. `scores` has the ratings by user and album, e.g. `{ "alice 1": 4.5 }`; the
 * token of alice is "alice". A request is named by its method and path, e.g. "GET /api/albums/1".
 */
function startServer(scores: Record<string, number> = {}) {
  const requests: { name: string; body: unknown; token: string | undefined }[] = [];
  const failures = new Map<string, number>();
  const holds = new Map<string, Promise<void>>();

  function album(id: string): AlbumDetail {
    const albumScores = Object.entries(scores)
      .filter(([key]) => key.endsWith(` ${id}`))
      .map(([, score]) => score);
    const count = albumScores.length;
    return {
      id: Number(id),
      title: TITLES[id],
      artist: "Someone",
      year: null,
      genres: [],
      label: null,
      cover_url: null,
      tracklist: [],
      discogs_id: null,
      average_rating:
        count === 0 ? null : albumScores.reduce((sum, score) => sum + score, 0) / count,
      rating_count: count,
    };
  }

  function answerRating(method: string, key: string, body: unknown): Response {
    if (method === "PUT") {
      scores[key] = (body as { score: number }).score;
      return json({ score: scores[key] });
    }
    // Not the real detail text: the page must decide on the status code.
    if (!(key in scores)) return json({ detail: "Nothing here" }, 404);
    if (method === "GET") return json({ score: scores[key] });
    delete scores[key];
    return new Response(null, { status: 204 });
  }

  function answer(name: string, body: unknown, token: string | undefined): Response {
    const failure = failures.get(name);
    if (failure !== undefined) return json({ detail: "No" }, failure);

    const [method, path] = name.split(" ");
    const [, id, rating] = /^\/api\/albums\/(\d+)(\/rating)?$/.exec(path) ?? [];
    if (rating) {
      return token ? answerRating(method, `${token} ${id}`, body) : json({ detail: "No" }, 401);
    }
    if (id) return json(album(id));
    switch (path) {
      case "/api/albums":
        return json({ items: [album("1"), album("2")], total: 2, page: 1, page_size: 20 });
      case "/api/rankings": {
        const items = [album("1"), album("2")]
          .filter((entry) => entry.rating_count > 0)
          .map((entry, index) => ({
            position: index + 1,
            album: entry,
            ranking_score: entry.average_rating,
            rating_count: entry.rating_count,
          }));
        return json({ items, total: items.length, page: 1, page_size: 20 });
      }
      case "/api/auth/login":
        return json({
          access_token: (body as { username: string }).username,
          token_type: "bearer",
        });
      case "/api/users/me":
        return json({ id: 1, username: token });
      default:
        // The values of the catalogue filters.
        return json([]);
    }
  }

  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    const name = `${init.method} ${url.split("?")[0]}`;
    const body: unknown = init.body ? JSON.parse(init.body as string) : undefined;
    const token = new Headers(init.headers).get("Authorization")?.replace("Bearer ", "");
    requests.push({ name, body, token });
    // The server does its work at once: only the answer can be late.
    const response = answer(name, body, token);
    await holds.get(name);
    return response;
  });

  return {
    scores,
    requests,
    /** The requests that change a rating, with the score they send. */
    changes: () =>
      requests
        .filter(({ name }) => /^(PUT|DELETE) /.test(name))
        .map(({ name, body }) => (body === undefined ? [name] : [name, body])),
    fail: (name: string, status: number) => failures.set(name, status),
    repair: (name: string) => failures.delete(name),
    /** Hold back the answers to these requests until the function returned is called. */
    hold(name: string) {
      let release = () => {};
      holds.set(name, new Promise((resolve) => (release = resolve)));
      return async () => {
        holds.delete(name);
        release();
        await advance(100);
      };
    },
  };
}

function renderApp(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Link to="/albums/1">Open album 1</Link>
      <Link to="/albums/2">Open album 2</Link>
      <App />
    </MemoryRouter>,
  );
  return userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
}

/** Album 1, open for alice and with her rating loaded. */
async function renderAlbumForAlice() {
  startSession("alice");
  const user = renderApp("/albums/1");
  await findStars();
  return user;
}

type User = ReturnType<typeof renderApp>;

async function openAlbum(user: User, id: string) {
  await user.click(screen.getByRole("link", { name: `Open album ${id}` }));
  await findAlbum(id);
}

async function openCatalogue(user: User) {
  await user.click(screen.getByRole("link", { name: "Catalogue" }));
}

async function openRankings(user: User) {
  await user.click(screen.getByRole("link", { name: "Rankings" }));
}

async function logIn(user: User, username: string) {
  const page = within(screen.getByRole("main"));
  await user.type(page.getByLabelText("Username"), username);
  await user.type(page.getByLabelText("Password"), "Bluetrain!");
  await user.click(page.getByRole("button", { name: "Log in" }));
}

function findAlbum(id: string) {
  return screen.findByRole("heading", { level: 1, name: TITLES[id] });
}

function findStars() {
  return screen.findByRole("group", { name: "Your rating" });
}

function star(name: string) {
  return screen.getByRole("radio", { name });
}

function checkedStars() {
  return screen
    .getAllByRole<HTMLInputElement>("radio")
    .filter((radio) => radio.checked)
    .map((radio) => radio.getAttribute("aria-label"));
}

function saveButton() {
  return screen.getByRole("button", { name: "Save" });
}

function removeButton() {
  return screen.getByRole("button", { name: "Remove rating" });
}

function queryRemoveButton() {
  return screen.queryByRole("button", { name: "Remove rating" });
}

async function advance(ms: number) {
  await act(() => vi.advanceTimersByTimeAsync(ms));
}

/** What the browser does in this tab when another tab logs in or out. */
function changeTokenInAnotherTab(token: string | null) {
  if (token === null) {
    localStorage.removeItem("diskbro.token");
  } else {
    localStorage.setItem("diskbro.token", token);
  }
  act(() => {
    window.dispatchEvent(new StorageEvent("storage", { key: "diskbro.token", newValue: token }));
  });
}

beforeEach(() => {
  // Without shouldAdvanceTime, the findBy… queries never end.
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  vi.useRealTimers();
});

describe("logged out", () => {
  it("shows the average, the count and a login link instead of the stars", async () => {
    startServer({ "carol 1": 4 });

    renderApp("/albums/1");

    expect(await screen.findByText("4 (1 rating)")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: LOGIN_LINK })).toBeInTheDocument();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save" })).not.toBeInTheDocument();
  });

  it("comes back to the same album, with the stars, after the login", async () => {
    startServer();
    const user = renderApp("/albums/2");

    await user.click(await screen.findByRole("link", { name: LOGIN_LINK }));
    await logIn(user, "alice");

    expect(await findAlbum("2")).toBeInTheDocument();
    expect(await findStars()).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: LOGIN_LINK })).not.toBeInTheDocument();
  });
});

describe("the saved rating", () => {
  it("is empty stars for an album not rated yet", async () => {
    startServer({ "carol 1": 4 });

    await renderAlbumForAlice();

    expect(screen.getAllByRole("radio")).toHaveLength(10);
    expect(checkedStars()).toEqual([]);
    expect(queryRemoveButton()).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText("Could not load your rating")).not.toBeInTheDocument();
  });

  it.each([
    [0.5, "0.5 stars"],
    [1, "1 star"],
    [4.5, "4.5 stars"],
  ])("of %s is chosen and written as %s", async (score, name) => {
    startServer({ "alice 1": score });

    await renderAlbumForAlice();

    expect(checkedStars()).toEqual([name]);
    expect(screen.getByText(name)).toBeInTheDocument();
    expect(removeButton()).toBeInTheDocument();
  });

  it("is loading until the answer arrives", async () => {
    const server = startServer({ "alice 1": 3 });
    const answerRating = server.hold(`GET ${RATING}`);
    startSession("alice");

    renderApp("/albums/1");

    expect(await screen.findByText("Loading your rating…")).toBeInTheDocument();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    await answerRating();
    expect(checkedStars()).toEqual(["3 stars"]);
    expect(screen.queryByText("Loading your rating…")).not.toBeInTheDocument();
  });

  it("can be loaded again after an error, with the album still on the page", async () => {
    const server = startServer({ "alice 1": 3 });
    server.fail(`GET ${RATING}`, 500);
    startSession("alice");
    const user = renderApp("/albums/1");
    await findAlbum("1");

    // A failed request is retried after 1, 2 and 4 seconds.
    await advance(8000);
    expect(screen.getByText("Could not load your rating")).toBeInTheDocument();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Kind of Blue" })).toBeInTheDocument();
    expect(screen.getByText("3 (1 rating)")).toBeInTheDocument();

    server.repair(`GET ${RATING}`);
    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(await findStars()).toBeInTheDocument();
    expect(checkedStars()).toEqual(["3 stars"]);
    expect(screen.queryByText("Could not load your rating")).not.toBeInTheDocument();
  });
});

describe("Save", () => {
  it("sends the chosen half star, which alone sends nothing", async () => {
    const server = startServer({ "carol 1": 3.5 });
    const user = await renderAlbumForAlice();

    await user.click(star("4.5 stars"));
    expect(checkedStars()).toEqual(["4.5 stars"]);
    expect(screen.getByText("4.5 stars")).toBeInTheDocument();
    expect(server.changes()).toEqual([]);

    await user.click(saveButton());

    expect(await screen.findByText("4 (2 ratings)")).toBeInTheDocument();
    expect(server.changes()).toEqual([[`PUT ${RATING}`, { score: 4.5 }]]);
    expect(checkedStars()).toEqual(["4.5 stars"]);
    expect(removeButton()).toBeInTheDocument();
  });

  it("replaces the score saved before", async () => {
    const server = startServer({ "alice 1": 3 });
    const user = await renderAlbumForAlice();

    await user.click(star("5 stars"));
    await user.click(saveButton());

    expect(await screen.findByText("5 (1 rating)")).toBeInTheDocument();
    expect(server.changes()).toEqual([[`PUT ${RATING}`, { score: 5 }]]);
    expect(checkedStars()).toEqual(["5 stars"]);
  });

  it("does nothing before a choice", async () => {
    const server = startServer();
    const user = await renderAlbumForAlice();

    await user.click(saveButton());

    expect(saveButton()).toHaveAttribute("aria-disabled", "true");
    expect(server.changes()).toEqual([]);
  });

  it("does nothing when the saved value is chosen again", async () => {
    const server = startServer({ "alice 1": 3 });
    const user = await renderAlbumForAlice();
    await user.click(star("4 stars"));
    expect(saveButton()).toHaveAttribute("aria-disabled", "false");
    await user.click(star("3 stars"));

    await user.click(saveButton());

    expect(saveButton()).toHaveAttribute("aria-disabled", "true");
    expect(server.changes()).toEqual([]);
  });

  it("does nothing after a save", async () => {
    const server = startServer();
    const user = await renderAlbumForAlice();
    await user.click(star("4 stars"));
    await user.click(saveButton());
    await screen.findByText("4 (1 rating)");

    await user.click(saveButton());

    expect(saveButton()).toHaveAttribute("aria-disabled", "true");
    expect(server.changes()).toHaveLength(1);
  });

  it("keeps a star chosen while the one before is being saved", async () => {
    const server = startServer();
    const answerSave = server.hold(`PUT ${RATING}`);
    const user = await renderAlbumForAlice();
    await user.click(star("4 stars"));
    await user.click(saveButton());

    await user.click(star("2 stars"));
    await answerSave();

    expect(checkedStars()).toEqual(["2 stars"]);
    expect(saveButton()).toHaveAttribute("aria-disabled", "false");
  });

  it("keeps the choice after an error, and a second try works", async () => {
    const server = startServer({ "alice 1": 3 });
    server.fail(`PUT ${RATING}`, 500);
    const user = await renderAlbumForAlice();
    await user.click(star("4.5 stars"));

    await user.click(saveButton());
    expect(await screen.findByRole("alert")).toHaveTextContent(GENERAL_ERROR);
    expect(checkedStars()).toEqual(["4.5 stars"]);
    expect(screen.getByText("3 (1 rating)")).toBeInTheDocument();

    server.repair(`PUT ${RATING}`);
    await user.click(saveButton());

    expect(await screen.findByText("4.5 (1 rating)")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(checkedStars()).toEqual(["4.5 stars"]);
  });

  it("is not undone by an older request answered after it", async () => {
    const server = startServer({ "alice 1": 3 });
    const user = await renderAlbumForAlice();
    const answerOldRequest = server.hold(`GET ${RATING}`);
    // TanStack Query requests the rating again when the user comes back to the browser tab.
    window.dispatchEvent(new Event("visibilitychange"));
    await advance(0);
    expect(server.requests.filter(({ name }) => name === `GET ${RATING}`)).toHaveLength(2);

    await user.click(star("4.5 stars"));
    await user.click(saveButton());
    await screen.findByText("4.5 (1 rating)");
    await answerOldRequest();

    expect(checkedStars()).toEqual(["4.5 stars"]);
  });
});

describe("Remove rating", () => {
  it("removes at once and empties the stars", async () => {
    const server = startServer({ "alice 1": 3, "carol 1": 4 });
    const user = await renderAlbumForAlice();
    expect(screen.getByText("3.5 (2 ratings)")).toBeInTheDocument();

    await user.click(removeButton());

    expect(await screen.findByText("4 (1 rating)")).toBeInTheDocument();
    expect(server.changes()).toEqual([[`DELETE ${RATING}`]]);
    expect(checkedStars()).toEqual([]);
    expect(queryRemoveButton()).not.toBeInTheDocument();
  });

  it("gives the same result when the rating was already removed elsewhere", async () => {
    const server = startServer({ "alice 1": 3, "carol 1": 4 });
    const user = await renderAlbumForAlice();
    delete server.scores["alice 1"];

    await user.click(removeButton());

    expect(await screen.findByText("4 (1 rating)")).toBeInTheDocument();
    expect(server.changes()).toEqual([[`DELETE ${RATING}`]]);
    expect(checkedStars()).toEqual([]);
    expect(queryRemoveButton()).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("keeps the choice after an error, and a second try works", async () => {
    const server = startServer({ "alice 1": 3 });
    server.fail(`DELETE ${RATING}`, 500);
    const user = await renderAlbumForAlice();
    await user.click(star("4.5 stars"));

    await user.click(removeButton());
    expect(await screen.findByRole("alert")).toHaveTextContent(GENERAL_ERROR);
    expect(checkedStars()).toEqual(["4.5 stars"]);

    server.repair(`DELETE ${RATING}`);
    await user.click(removeButton());

    expect(await screen.findByText("No ratings yet")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(checkedStars()).toEqual([]);
  });

  it("keeps a star chosen while the rating is being removed", async () => {
    const server = startServer({ "alice 1": 3 });
    const answerRemoval = server.hold(`DELETE ${RATING}`);
    const user = await renderAlbumForAlice();
    await user.click(removeButton());

    await user.click(star("2 stars"));
    await answerRemoval();

    expect(checkedStars()).toEqual(["2 stars"]);
    expect(star("2 stars")).toHaveFocus();
    expect(saveButton()).toHaveAttribute("aria-disabled", "false");
    expect(queryRemoveButton()).not.toBeInTheDocument();
  });

  it("leaves the keyboard focus on Save when its own button goes away", async () => {
    startServer({ "alice 1": 3 });
    const user = await renderAlbumForAlice();
    removeButton().focus();

    await user.keyboard("{Enter}");
    await screen.findByText("No ratings yet");

    expect(queryRemoveButton()).not.toBeInTheDocument();
    expect(saveButton()).toHaveFocus();
  });
});

describe("catalogue", () => {
  it("shows the new average after a save", async () => {
    startServer({ "carol 1": 4 });
    startSession("alice");
    const user = renderApp("/");
    expect(await screen.findByText("★ 4")).toBeInTheDocument();
    await openAlbum(user, "1");
    await findStars();

    await user.click(star("5 stars"));
    await user.click(saveButton());
    await screen.findByText("4.5 (2 ratings)");
    await openCatalogue(user);

    expect(await screen.findByText("★ 4.5")).toBeInTheDocument();
    expect(screen.queryByText("★ 4")).not.toBeInTheDocument();
  });

  it("shows no average after the last rating is removed", async () => {
    startServer({ "alice 1": 3 });
    startSession("alice");
    const user = renderApp("/");
    expect(await screen.findByText("★ 3")).toBeInTheDocument();
    await openAlbum(user, "1");
    await findStars();

    await user.click(removeButton());
    await screen.findByText("No ratings yet");
    await openCatalogue(user);

    await vi.waitFor(() => expect(screen.queryByText(/★/)).not.toBeInTheDocument());
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
  });
});

describe("rankings", () => {
  it("shows the new average and count after a save", async () => {
    startServer({ "carol 1": 4 });
    startSession("alice");
    const user = renderApp("/rankings");
    expect(await screen.findByText("★ 4 (1 rating)")).toBeInTheDocument();
    await openAlbum(user, "1");
    await findStars();

    await user.click(star("5 stars"));
    await user.click(saveButton());
    await screen.findByText("4.5 (2 ratings)");
    await openRankings(user);

    expect(await screen.findByText("★ 4.5 (2 ratings)")).toBeInTheDocument();
    expect(screen.queryByText("★ 4 (1 rating)")).not.toBeInTheDocument();
  });

  it("removes the album after the last rating is removed", async () => {
    startServer({ "alice 1": 3 });
    startSession("alice");
    const user = renderApp("/rankings");
    expect(await screen.findByText("★ 3 (1 rating)")).toBeInTheDocument();
    await openAlbum(user, "1");
    await findStars();

    await user.click(removeButton());
    await screen.findByText("No ratings yet");
    await openRankings(user);

    expect(await screen.findByText("No rated albums yet")).toBeInTheDocument();
    expect(screen.queryByText("Kind of Blue")).not.toBeInTheDocument();
  });
});

it("can be given with the keyboard alone", async () => {
  const server = startServer();
  const user = await renderAlbumForAlice();
  screen.getByRole("link", { name: "Open album 1" }).focus();
  while (document.activeElement !== star("0.5 stars")) await user.tab();

  await user.keyboard(" ");
  const chosen = [checkedStars()];
  for (let step = 1; step < 10; step++) {
    await user.keyboard("{ArrowRight}");
    chosen.push(checkedStars());
  }
  await user.keyboard("{Enter}");

  expect(chosen).toEqual(ALL_NAMES.map((name) => [name]));
  expect(await screen.findByText("5 (1 rating)")).toBeInTheDocument();
  expect(server.changes()).toEqual([[`PUT ${RATING}`, { score: 5 }]]);
});

it.each([
  ["Save twice", [saveButton, saveButton], [`PUT ${RATING}`, { score: 4.5 }]],
  ["Remove rating twice", [removeButton, removeButton], [`DELETE ${RATING}`]],
  ["Save, then Remove rating", [saveButton, removeButton], [`PUT ${RATING}`, { score: 4.5 }]],
  ["Remove rating, then Save", [removeButton, saveButton], [`DELETE ${RATING}`]],
])("sends one request after two quick clicks: %s", async (_name, buttons, request) => {
  const server = startServer({ "alice 1": 3 });
  const answers = [server.hold(`PUT ${RATING}`), server.hold(`DELETE ${RATING}`)];
  const user = await renderAlbumForAlice();
  await user.click(star("4.5 stars"));

  // In one `act`, because the page would render before the next click.
  act(() => {
    for (const button of buttons) button().click();
  });

  expect(server.changes()).toEqual([request]);
  expect(saveButton()).toHaveAttribute("aria-disabled", "true");
  expect(removeButton()).toHaveAttribute("aria-disabled", "true");
  for (const answer of answers) await answer();
  expect(server.changes()).toEqual([request]);
});

describe("another album or user", () => {
  it("never gets the choice made for an album", async () => {
    startServer({ "alice 1": 3 });
    const user = await renderAlbumForAlice();
    // Both albums are in the cache, so that nothing shows "Loading…" in between.
    await openAlbum(user, "2");
    await findStars();
    await openAlbum(user, "1");
    await user.click(star("4.5 stars"));

    await openAlbum(user, "2");
    expect(checkedStars()).toEqual([]);
    expect(queryRemoveButton()).not.toBeInTheDocument();

    await openAlbum(user, "1");
    expect(checkedStars()).toEqual(["3 stars"]);
  });

  it("never gets the rating of a user who logged out", async () => {
    const server = startServer({ "alice 1": 3 });
    const user = await renderAlbumForAlice();
    await user.click(star("4.5 stars"));
    const answerBob = server.hold(`GET ${RATING}`);

    await user.click(screen.getByRole("button", { name: "Log out" }));
    await openAlbum(user, "1");
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: LOGIN_LINK }));
    await logIn(user, "bob");

    expect(await screen.findByText("Loading your rating…")).toBeInTheDocument();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    await answerBob();
    expect(checkedStars()).toEqual([]);
  });

  it("sends no rating request without a token after a logout in another tab", async () => {
    const server = startServer({ "alice 1": 3 });
    await renderAlbumForAlice();

    changeTokenInAnotherTab(null);
    await advance(100);

    expect(await screen.findByRole("link", { name: LOGIN_LINK })).toBeInTheDocument();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    const ratingRequests = server.requests.filter(({ name }) => name === `GET ${RATING}`);
    expect(ratingRequests.map(({ token }) => token)).toEqual(["alice"]);
  });

  it("never gets the choice of a user replaced in another tab", async () => {
    startServer({ "alice 1": 3, "bob 1": 2 });
    const user = await renderAlbumForAlice();
    await user.click(star("4.5 stars"));

    changeTokenInAnotherTab("bob");
    await advance(100);

    expect(checkedStars()).toEqual(["2 stars"]);
    expect(saveButton()).toHaveAttribute("aria-disabled", "true");
  });

  it("keeps their own rating when a save of the user before is answered late", async () => {
    const server = startServer({ "bob 1": 2 });
    const answerAlice = server.hold(`PUT ${RATING}`);
    const user = await renderAlbumForAlice();
    await user.click(star("4.5 stars"));
    await user.click(saveButton());
    changeTokenInAnotherTab("bob");
    await advance(100);
    expect(checkedStars()).toEqual(["2 stars"]);

    await answerAlice();

    expect(server.scores).toEqual({ "alice 1": 4.5, "bob 1": 2 });
    expect(checkedStars()).toEqual(["2 stars"]);
  });

  it("still loads their own rating when a save of the user before is answered first", async () => {
    const server = startServer({ "bob 1": 2 });
    const answerAlice = server.hold(`PUT ${RATING}`);
    const user = await renderAlbumForAlice();
    await user.click(star("4.5 stars"));
    await user.click(saveButton());
    const answerBob = server.hold(`GET ${RATING}`);
    changeTokenInAnotherTab("bob");
    await advance(100);

    await answerAlice();
    await answerBob();

    expect(checkedStars()).toEqual(["2 stars"]);
  });

  it("sees the new average when a save ends after the logout", async () => {
    const server = startServer({ "carol 1": 3 });
    const answerSave = server.hold(`PUT ${RATING}`);
    const user = await renderAlbumForAlice();
    await user.click(star("5 stars"));
    await user.click(saveButton());
    // The server saves the score only after the page has loaded the album again.
    delete server.scores["alice 1"];
    changeTokenInAnotherTab(null);
    await advance(100);
    expect(screen.getByText("3 (1 rating)")).toBeInTheDocument();

    server.scores["alice 1"] = 5;
    await answerSave();

    expect(await screen.findByText("4 (2 ratings)")).toBeInTheDocument();
  });
});

it.each([
  ["Save", `PUT ${RATING}`],
  ["Remove rating", `DELETE ${RATING}`],
])("shows the login link on the same page when the login has expired at %s", async (name, sent) => {
  const server = startServer({ "alice 1": 3 });
  server.fail(sent, 401);
  const user = await renderAlbumForAlice();
  await user.click(star("4.5 stars"));

  await user.click(screen.getByRole("button", { name }));

  expect(await screen.findByRole("link", { name: LOGIN_LINK })).toBeInTheDocument();
  expect(await findAlbum("1")).toBeInTheDocument();
  expect(screen.queryByRole("radio")).not.toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
