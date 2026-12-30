import { onlineManager } from "@tanstack/react-query";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AlbumDetail } from "../api/albums";
import { App } from "../App";

const KIND_OF_BLUE: AlbumDetail = {
  id: 1,
  title: "Kind of Blue",
  artist: "Miles Davis",
  year: 1959,
  genres: ["Jazz", "Folk, World, & Country"],
  label: "Columbia",
  cover_url: "https://example.com/kind-of-blue.jpg",
  tracklist: [
    { position: "A1", title: "So What", duration: "9:22" },
    { position: "A2", title: "Freddie Freeloader", duration: "9:46" },
    { position: "B1", title: "All Blues", duration: "11:33" },
  ],
  discogs_id: 1365432,
  average_rating: null,
  rating_count: 0,
};

const ABBEY_ROAD: AlbumDetail = {
  ...KIND_OF_BLUE,
  id: 2,
  title: "Abbey Road",
  artist: "The Beatles",
  cover_url: "https://example.com/abbey-road.jpg",
};

// Each call makes a new response, because a body can be read only once.
type Answer = () => Promise<Response>;

function found(album: AlbumDetail): Answer {
  return () => Promise.resolve(Response.json(album));
}

// Not the real detail text: the page must decide on the status code.
const notFound: Answer = () =>
  Promise.resolve(Response.json({ detail: "Nothing here" }, { status: 404 }));

const invalidId: Answer = () =>
  Promise.resolve(Response.json({ detail: [{ type: "int_parsing" }] }, { status: 422 }));

const serverError: Answer = () =>
  Promise.resolve(new Response("Internal Server Error", { status: 500 }));

const noAnswer: Answer = () => Promise.reject(new TypeError("Failed to fetch"));

const noRankings: Answer = () =>
  Promise.resolve(Response.json({ items: [], total: 0, page: 1, page_size: 20 }));

const emptyList: Answer = () => Promise.resolve(Response.json([]));

/** A test can change `answers` between two requests. */
function stubApi(answers: Record<string, Answer>) {
  const defaults: Record<string, Answer> = {
    "/api/rankings": noRankings,
    "/api/genres": emptyList,
    "/api/years": emptyList,
  };
  const fetchMock = vi.fn((url: string) => {
    const path = url.split("?")[0];
    return (answers[url] ?? defaults[path] ?? noAnswer)();
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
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

async function renderAlbum(fields: Partial<AlbumDetail> = {}) {
  const album = { ...KIND_OF_BLUE, ...fields };
  stubApi({ "/api/albums/1": found(album) });
  renderApp("/albums/1");
  await findHeading(album.title);
}

function findHeading(name: string) {
  return within(screen.getByRole("main")).findByRole("heading", { level: 1, name });
}

function queryHeading(name: string) {
  return screen.queryByRole("heading", { level: 1, name });
}

async function advance(ms: number) {
  await act(() => vi.advanceTimersByTimeAsync(ms));
}

/** A failed request is retried after 1, 2 and 4 seconds. */
async function waitForRetries() {
  await advance(8000);
}

/** TanStack Query requests the album again when the user comes back to the browser tab. */
async function comeBackToTab() {
  await act(async () => {
    window.dispatchEvent(new Event("visibilitychange"));
    await vi.advanceTimersByTimeAsync(0);
  });
}

function goOffline() {
  act(() => {
    window.dispatchEvent(new Event("offline"));
  });
}

function goOnline() {
  act(() => {
    window.dispatchEvent(new Event("online"));
  });
}

beforeEach(() => {
  // Without shouldAdvanceTime, the findBy… queries never end.
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  vi.useRealTimers();
  onlineManager.setOnline(true);
});

describe("album", () => {
  it("shows every field of the album inside the layout", async () => {
    const fetchMock = stubApi({ "/api/albums/1": found(KIND_OF_BLUE) });

    renderApp("/albums/1");

    expect(await findHeading("Kind of Blue")).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["/api/albums/1"]);
    expect(within(screen.getByRole("banner")).getByRole("navigation")).toBeInTheDocument();
    expect(screen.getByText("Miles Davis")).toBeInTheDocument();
    expect(screen.getByText("1959")).toBeInTheDocument();
    expect(screen.getByText("Jazz")).toBeInTheDocument();
    expect(screen.getByText("Columbia")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Cover of Kind of Blue" })).toHaveAttribute(
      "src",
      "https://example.com/kind-of-blue.jpg",
    );
    expect(trackRows()).toEqual([
      ["A1", "So What", "9:22"],
      ["A2", "Freddie Freeloader", "9:46"],
      ["B1", "All Blues", "11:33"],
    ]);
  });

  it("shows each genre as a separate item, also when a name has commas", async () => {
    await renderAlbum({ genres: ["Jazz", "Folk, World, & Country"] });

    const items = within(screen.getByRole("main")).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual(["Jazz", "Folk, World, & Country"]);
  });

  it("shows the names of the rows that have a value", async () => {
    await renderAlbum();

    expect(screen.getAllByRole("term").map((term) => term.textContent)).toEqual([
      "Year",
      "Genres",
      "Label",
    ]);
  });

  it("leaves out the rows without a value", async () => {
    await renderAlbum({ year: null, genres: [], label: null });

    expect(screen.queryByRole("term")).not.toBeInTheDocument();
    expect(screen.queryByRole("definition")).not.toBeInTheDocument();
    expect(screen.getByRole("main")).not.toHaveTextContent(/year|genres|label|null/i);
  });

  it("says that there is no tracklist when it is empty", async () => {
    await renderAlbum({ tracklist: [] });

    expect(screen.getByRole("heading", { level: 2, name: "Tracklist" })).toBeInTheDocument();
    expect(screen.getByText("No tracklist available")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("leaves the duration of a track empty when it is unknown", async () => {
    await renderAlbum({ tracklist: [{ position: "A1", title: "So What", duration: null }] });

    expect(trackRows()).toEqual([["A1", "So What", ""]]);
    expect(screen.getByRole("main")).not.toHaveTextContent("null");
  });

  it("says that there are no ratings yet", async () => {
    await renderAlbum({ average_rating: null, rating_count: 0 });

    expect(screen.getByText("No ratings yet")).toBeInTheDocument();
  });

  it.each([
    [4.3, 12, "4.3 (12 ratings)"],
    [4, 12, "4 (12 ratings)"],
    [4.5, 1, "4.5 (1 rating)"],
  ])("shows an average of %s with a count of %s as %s", async (average, count, text) => {
    await renderAlbum({ average_rating: average, rating_count: count });

    expect(screen.getByText(text)).toBeInTheDocument();
    expect(screen.queryByText("No ratings yet")).not.toBeInTheDocument();
  });

  it("credits Discogs between the label and the rating", async () => {
    await renderAlbum({ discogs_id: 1365432 });

    const link = screen.getByRole("link", { name: "Data provided by Discogs." });
    expect(link).toHaveAttribute("href", "https://www.discogs.com/release/1365432");
    expect(link.getAttribute("rel") ?? "").not.toContain("nofollow");
    expectInOrder([
      screen.getByText("Columbia"),
      link,
      screen.getByRole("heading", { level: 2, name: "Rating" }),
      screen.getByRole("heading", { level: 2, name: "Tracklist" }),
    ]);
  });

  it("does not credit Discogs for an album that is not from there", async () => {
    await renderAlbum({ discogs_id: null });

    expect(screen.getByRole("main")).not.toHaveTextContent("Discogs");
    const links = within(screen.getByRole("main")).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual(["Log in to rate this album"]);
  });
});

describe("scroll position", () => {
  it("goes to the top when an album is opened from a link", async () => {
    stubApi({ "/api/albums/1": found(KIND_OF_BLUE) });
    const scrollTo = vi.spyOn(window, "scrollTo");
    const user = renderApp("/rankings");

    await user.click(screen.getByRole("link", { name: "Open album 1" }));

    expect(await findHeading("Kind of Blue")).toBeInTheDocument();
    expect(scrollTo.mock.calls).toEqual([[0, 0]]);
  });

  it("goes to the top when a second album is opened from the first one", async () => {
    stubApi({ "/api/albums/1": found(KIND_OF_BLUE), "/api/albums/2": found(ABBEY_ROAD) });
    const scrollTo = vi.spyOn(window, "scrollTo");
    const user = renderApp("/rankings");
    await user.click(screen.getByRole("link", { name: "Open album 1" }));
    await findHeading("Kind of Blue");
    scrollTo.mockClear();

    await user.click(screen.getByRole("link", { name: "Open album 2" }));

    expect(await findHeading("Abbey Road")).toBeInTheDocument();
    expect(scrollTo.mock.calls).toEqual([[0, 0]]);
  });

  it("is left to the browser after a reload", async () => {
    const scrollTo = vi.spyOn(window, "scrollTo");

    await renderAlbum();

    expect(scrollTo).not.toHaveBeenCalled();
  });
});

describe("cover", () => {
  it("is a vinyl when the album has no cover", async () => {
    await renderAlbum({ cover_url: null });

    expect(screen.getAllByRole("img")).toEqual([screen.getByRole("img", { name: "No cover" })]);
  });

  it("is a vinyl when the image does not load", async () => {
    await renderAlbum();

    fireEvent.error(screen.getByRole("img", { name: "Cover of Kind of Blue" }));

    expect(screen.getAllByRole("img")).toEqual([screen.getByRole("img", { name: "No cover" })]);
  });

  it("is the next album's own cover after one that does not load", async () => {
    stubApi({ "/api/albums/1": found(KIND_OF_BLUE), "/api/albums/2": found(ABBEY_ROAD) });
    // Album 2 first, so that it is in the cache and shows without "Loading…" in between.
    const user = renderApp("/albums/2");
    await findHeading("Abbey Road");
    await user.click(screen.getByRole("link", { name: "Open album 1" }));
    fireEvent.error(await screen.findByRole("img", { name: "Cover of Kind of Blue" }));
    expect(screen.getByRole("img", { name: "No cover" })).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: "Open album 2" }));

    expect(screen.getByRole("img", { name: "Cover of Abbey Road" })).toHaveAttribute(
      "src",
      "https://example.com/abbey-road.jpg",
    );
    expect(screen.queryByRole("img", { name: "No cover" })).not.toBeInTheDocument();
  });
});

describe("loading and errors", () => {
  it("shows that the album is loading until the answer arrives", async () => {
    stubApi({
      "/api/albums/1": async () => {
        await new Promise((resolve) => setTimeout(resolve, 5000));
        return Response.json(KIND_OF_BLUE);
      },
    });

    renderApp("/albums/1");

    expect(screen.getByText("Loading…")).toBeInTheDocument();
    await advance(5000);
    expect(await findHeading("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
  });

  it.each([
    ["404", "/albums/999", "/api/albums/999", notFound],
    ["422", "/albums/abc", "/api/albums/abc", invalidId],
    // The id is one part of the address, also when it has special characters in it.
    ["422 to an id with a question mark", "/albums/1%3Fx", "/api/albums/1%3Fx", invalidId],
  ])("says that the album is not found on a %s", async (_name, path, url, answer) => {
    const fetchMock = stubApi({ [url]: answer });

    renderApp(path);

    expect(await findHeading("Album not found")).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([sentUrl]) => sentUrl)).toEqual([url]);
    expect(
      within(screen.getByRole("main")).getByRole("link", { name: "Back to the catalogue" }),
    ).toHaveAttribute("href", "/");
    expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  });

  it.each([
    ["a 500", serverError],
    ["no answer", noAnswer],
  ])("offers to try again after %s", async (_name, answer) => {
    const answers = { "/api/albums/1": answer };
    stubApi(answers);
    const user = renderApp("/albums/1");

    await advance(5000);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    await advance(3000);
    expect(queryHeading("Could not load the album")).toBeInTheDocument();
    expect(screen.queryByText("Loading…")).not.toBeInTheDocument();

    answers["/api/albums/1"] = found(KIND_OF_BLUE);
    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(await findHeading("Kind of Blue")).toBeInTheDocument();
    expect(queryHeading("Could not load the album")).not.toBeInTheDocument();
  });

  it("offers to try again when the browser is offline and there is no answer", async () => {
    stubApi({ "/api/albums/1": noAnswer });
    const user = renderApp("/");
    goOffline();

    await user.click(screen.getByRole("link", { name: "Open album 1" }));
    await waitForRetries();

    expect(queryHeading("Could not load the album")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
    expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
  });

  it("loads the album by itself when the network comes back", async () => {
    const answers = { "/api/albums/1": noAnswer };
    stubApi(answers);
    const user = renderApp("/");
    goOffline();
    await user.click(screen.getByRole("link", { name: "Open album 1" }));
    await waitForRetries();
    expect(queryHeading("Could not load the album")).toBeInTheDocument();

    answers["/api/albums/1"] = found(KIND_OF_BLUE);
    goOnline();

    expect(await findHeading("Kind of Blue")).toBeInTheDocument();
  });

  it("shows the album when the browser is offline but the API answers", async () => {
    stubApi({ "/api/albums/1": found(KIND_OF_BLUE) });
    const user = renderApp("/");
    goOffline();

    await user.click(screen.getByRole("link", { name: "Open album 1" }));

    expect(await findHeading("Kind of Blue")).toBeInTheDocument();
  });

  it("keeps the album on the page when a later request fails", async () => {
    const answers = { "/api/albums/1": found(KIND_OF_BLUE) };
    const fetchMock = stubApi(answers);
    renderApp("/albums/1");
    await findHeading("Kind of Blue");

    answers["/api/albums/1"] = serverError;
    await comeBackToTab();

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expectOnlyAlbum();

    await waitForRetries();

    expect(fetchMock).toHaveBeenCalledTimes(5);
    expectOnlyAlbum();
  });

  it("does not bring back an album that a later request did not find", async () => {
    const answers = { "/api/albums/1": found(KIND_OF_BLUE) };
    const fetchMock = stubApi(answers);
    renderApp("/albums/1");
    await findHeading("Kind of Blue");

    answers["/api/albums/1"] = notFound;
    await comeBackToTab();

    expect(await findHeading("Album not found")).toBeInTheDocument();
    expect(queryHeading("Kind of Blue")).not.toBeInTheDocument();

    answers["/api/albums/1"] = serverError;
    await comeBackToTab();
    await waitForRetries();

    expect(fetchMock).toHaveBeenCalledTimes(6);
    expect(queryHeading("Album not found")).toBeInTheDocument();
    expect(queryHeading("Kind of Blue")).not.toBeInTheDocument();
  });
});

function trackRows() {
  const [header, ...rows] = within(screen.getByRole("table")).getAllByRole("row");
  expect(
    within(header)
      .getAllByRole("columnheader")
      .map((cell) => cell.textContent),
  ).toEqual(["Position", "Title", "Duration"]);
  return rows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent),
  );
}

function expectInOrder(elements: HTMLElement[]) {
  for (const [index, next] of elements.slice(1).entries()) {
    expect(elements[index].compareDocumentPosition(next)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  }
}

function expectOnlyAlbum() {
  expect(queryHeading("Kind of Blue")).toBeInTheDocument();
  expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
  expect(queryHeading("Could not load the album")).not.toBeInTheDocument();
}
