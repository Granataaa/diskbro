import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation, useNavigate } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AlbumDetail, AlbumSummary } from "../api/albums";
import type { RankingItem } from "../api/rankings";
import { App } from "../App";

const KIND_OF_BLUE: AlbumSummary = {
  id: 1,
  title: "Kind of Blue",
  artist: "Miles Davis",
  year: 1959,
  genres: ["Jazz"],
  cover_url: "https://example.com/kind-of-blue.jpg",
  average_rating: 4.3,
};

const HOMOGENIC: AlbumSummary = {
  id: 2,
  title: "Homogenic",
  artist: "Björk",
  year: 1997,
  genres: ["Electronic"],
  cover_url: null,
  average_rating: 4.5,
};

const KIND_OF_BLUE_RANKED: RankingItem = {
  position: 1,
  album: KIND_OF_BLUE,
  ranking_score: 4.06,
  rating_count: 12,
};

const HOMOGENIC_RANKED: RankingItem = {
  position: 2,
  album: HOMOGENIC,
  ranking_score: 3.67,
  rating_count: 1,
};

const KIND_OF_BLUE_DETAIL: AlbumDetail = {
  ...KIND_OF_BLUE,
  label: "Columbia",
  tracklist: [],
  discogs_id: 1365432,
  rating_count: 12,
};

// Each call makes a new response, because a body can be read only once.
type Answer = () => Promise<Response>;

function json(body: unknown): Answer {
  return () => Promise.resolve(Response.json(body));
}

/** One page of the rankings. `total` is the number of ranked albums in all the pages. */
function rankings(items: RankingItem[], { total = items.length, page = 1 } = {}): Answer {
  return json({ items, total, page, page_size: 20 });
}

function after(ms: number, answer: Answer): Answer {
  return async () => {
    await new Promise((resolve) => setTimeout(resolve, ms));
    return answer();
  };
}

const serverError: Answer = () =>
  Promise.resolve(new Response("Internal Server Error", { status: 500 }));

const noAnswer: Answer = () => Promise.reject(new TypeError("Failed to fetch"));

/**
 * The key is a path, or a path with its parameters, which comes first. A test can change `answers`
 * between two requests.
 */
function stubApi(answers: Record<string, Answer> = {}) {
  const defaults: Record<string, Answer> = {
    "/api/rankings": rankings([KIND_OF_BLUE_RANKED, HOMOGENIC_RANKED]),
    "/api/albums/1": json(KIND_OF_BLUE_DETAIL),
    "/api/genres": json(["Electronic", "Jazz"]),
    "/api/years": json([1997, 1959]),
  };
  const fetchMock = vi.fn((url: string) => {
    const path = url.split("?")[0];
    return (answers[url] ?? answers[path] ?? defaults[path] ?? noAnswer)();
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** The addresses of the rankings lists that the page requested, in order. */
function rankingRequests(fetchMock: ReturnType<typeof stubApi>) {
  return fetchMock.mock.calls.map(([url]) => url).filter((url) => url.startsWith("/api/rankings?"));
}

/** Stands for the address bar and the "Back" button of the browser. */
function BrowserBar() {
  const { pathname, search } = useLocation();
  const navigate = useNavigate();
  return (
    <>
      <output aria-label="Address">{pathname + search}</output>
      <button type="button" onClick={() => void navigate(-1)}>
        Back
      </button>
    </>
  );
}

/** The user opened `paths` one after the other, and is now on the last one. */
function renderApp(...paths: string[]) {
  render(
    <MemoryRouter initialEntries={paths}>
      <App />
      <BrowserBar />
    </MemoryRouter>,
  );
  return userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
}

type User = ReturnType<typeof renderApp>;

function goBack(user: User) {
  return user.click(screen.getByRole("button", { name: "Back" }));
}

function address() {
  return screen.getByRole("status", { name: "Address" }).textContent;
}

function menu(name: string) {
  return screen.getByRole("combobox", { name });
}

function queryMenu(name: string) {
  return screen.queryByRole("combobox", { name });
}

function optionsOf(name: string) {
  return within(menu(name))
    .getAllByRole("option")
    .map((option) => option.textContent);
}

function button(name: string) {
  return screen.getByRole("button", { name });
}

function queryButton(name: string) {
  return screen.queryByRole("button", { name });
}

function list() {
  return within(screen.getByRole("main")).getByRole("list");
}

async function advance(ms: number) {
  await act(() => vi.advanceTimersByTimeAsync(ms));
}

/** A failed request is retried after 1, 2 and 4 seconds. */
async function waitForRetries() {
  await advance(8000);
}

/** TanStack Query requests the list again when the user comes back to the browser tab. */
async function comeBackToTab() {
  await act(async () => {
    window.dispatchEvent(new Event("visibilitychange"));
    await vi.advanceTimersByTimeAsync(0);
  });
}

beforeEach(() => {
  // Without shouldAdvanceTime, the findBy… queries never end.
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  vi.useRealTimers();
});

describe("controls", () => {
  it("have a heading, Genre and Period menus, and hide year menus by default", async () => {
    stubApi();

    renderApp("/rankings");

    expect(screen.getByRole("heading", { level: 1, name: "Rankings" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "Jazz" })).toBeInTheDocument();
    expect(optionsOf("Genre")).toEqual(["All", "Electronic", "Jazz"]);
    expect(optionsOf("Period")).toEqual(["All time", "Year", "Decade", "Year range"]);
    expect(menu("Period")).toHaveValue("all");
    expect(queryMenu("Year")).not.toBeInTheDocument();
    expect(queryMenu("Decade")).not.toBeInTheDocument();
    expect(queryMenu("From year")).not.toBeInTheDocument();
    expect(queryMenu("To year")).not.toBeInTheDocument();
    expect(queryButton("Clear filters")).not.toBeInTheDocument();
  });

  it("infers Year mode from a direct equal-year address and requests those years", async () => {
    const fetchMock = stubApi();

    renderApp("/rankings?year_from=1997&year_to=1997");

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(menu("Period")).toHaveValue("year");
    expect(menu("Year")).toHaveValue("1997");
    expect(optionsOf("Year")).toEqual(["All", "1997", "1959"]);
    expect(rankingRequests(fetchMock)).toEqual([
      "/api/rankings?year_from=1997&year_to=1997&page=1",
    ]);
  });

  it("infers Decade mode from a direct decade address and requests those years", async () => {
    const fetchMock = stubApi();

    renderApp("/rankings?year_from=1990&year_to=1999");

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(menu("Period")).toHaveValue("decade");
    expect(menu("Decade")).toHaveValue("1990s");
    expect(optionsOf("Decade")).toEqual(["All", "1990s", "1950s"]);
    expect(rankingRequests(fetchMock)).toEqual([
      "/api/rankings?year_from=1990&year_to=1999&page=1",
    ]);
  });

  it("infers Year range mode from a direct custom range address", async () => {
    const fetchMock = stubApi();

    renderApp("/rankings?genre=Jazz&year_from=1959&year_to=1997&page=2");

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(menu("Genre")).toHaveValue("Jazz");
    expect(menu("Period")).toHaveValue("range");
    expect(menu("From year")).toHaveValue("1959");
    expect(menu("To year")).toHaveValue("1997");
    expect(rankingRequests(fetchMock)).toEqual([
      "/api/rankings?genre=Jazz&year_from=1959&year_to=1997&page=2",
    ]);
  });

  it.each([
    ["/rankings?year_from=1959", "1959", ""],
    ["/rankings?year_to=1997", "", "1997"],
  ])("infers Year range mode from a single-bound address %s", async (path, from, to) => {
    stubApi();

    renderApp(path);

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(menu("Period")).toHaveValue("range");
    expect(menu("From year")).toHaveValue(from);
    expect(menu("To year")).toHaveValue(to);
  });

  it("has only All in a menu whose values cannot be loaded", async () => {
    stubApi({ "/api/genres": serverError, "/api/years": serverError });

    renderApp("/rankings?period=range");
    await waitForRetries();

    expect(optionsOf("Genre")).toEqual(["All"]);
    expect(optionsOf("From year")).toEqual(["All"]);
    expect(optionsOf("To year")).toEqual(["All"]);
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
  });

  it("keeps the filters of the address selected when the options cannot be loaded", async () => {
    stubApi({ "/api/genres": serverError, "/api/years": serverError });

    renderApp("/rankings?genre=Jazz&year_from=1959&year_to=1997");
    await waitForRetries();

    expect(optionsOf("Genre")).toEqual(["All", "Jazz"]);
    expect(menu("Genre")).toHaveValue("Jazz");
    expect(optionsOf("From year")).toEqual(["All", "1959"]);
    expect(menu("From year")).toHaveValue("1959");
    expect(optionsOf("To year")).toEqual(["All", "1997"]);
    expect(menu("To year")).toHaveValue("1997");
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
  });

  it("keeps a URL decade selected when the years cannot be loaded", async () => {
    stubApi({ "/api/years": serverError });

    renderApp("/rankings?year_from=1990&year_to=1999");
    await waitForRetries();

    expect(menu("Period")).toHaveValue("decade");
    expect(optionsOf("Decade")).toEqual(["All", "1990s"]);
    expect(menu("Decade")).toHaveValue("1990s");
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
  });

  it("shows a genre that no album has as selected", async () => {
    stubApi({ "/api/rankings?genre=jazz&page=1": rankings([]) });

    renderApp("/rankings?genre=jazz");

    expect(await screen.findByText("No albums found")).toBeInTheDocument();
    expect(menu("Genre")).toHaveValue("jazz");
  });

  it.each([
    "/rankings?page=abc",
    "/rankings?page=0",
    "/rankings?year_from=abc",
    "/rankings?year_to=abc",
  ])("ignore the wrong number in %s", async (path) => {
    const fetchMock = stubApi();

    renderApp(path);

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(menu("Period")).toHaveValue("all");
    expect(queryMenu("From year")).not.toBeInTheDocument();
    expect(rankingRequests(fetchMock)).toEqual(["/api/rankings?page=1"]);
  });

  it("does not show Clear filters or send period to the API when only a period mode is open", async () => {
    const fetchMock = stubApi();

    renderApp("/rankings?period=year");

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(menu("Period")).toHaveValue("year");
    expect(menu("Year")).toHaveValue("");
    expect(queryButton("Clear filters")).not.toBeInTheDocument();
    expect(rankingRequests(fetchMock)).toEqual(["/api/rankings?page=1"]);
  });
});

describe("filters", () => {
  it("updates the list when the Genre menu changes", async () => {
    stubApi({ "/api/rankings?genre=Jazz&page=1": rankings([KIND_OF_BLUE_RANKED]) });
    const user = renderApp("/rankings");
    await screen.findByText("Homogenic");
    await within(menu("Genre")).findByRole("option", { name: "Jazz" });

    await user.selectOptions(menu("Genre"), "Jazz");

    await vi.waitFor(() => expect(screen.queryByText("Homogenic")).not.toBeInTheDocument());
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
    expect(menu("Genre")).toHaveValue("Jazz");
  });

  it("filters by a single year in Year mode", async () => {
    const fetchMock = stubApi({
      "/api/rankings?year_from=1959&year_to=1959&page=1": rankings([KIND_OF_BLUE_RANKED]),
    });
    const user = renderApp("/rankings");
    await screen.findByText("Homogenic");
    await user.selectOptions(menu("Period"), "year");
    await within(menu("Year")).findByRole("option", { name: "1959" });

    await user.selectOptions(menu("Year"), "1959");

    await vi.waitFor(() => expect(screen.queryByText("Homogenic")).not.toBeInTheDocument());
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
    expect(address()).toBe("/rankings?period=year&year_from=1959&year_to=1959");
    expect(rankingRequests(fetchMock)).toContain(
      "/api/rankings?year_from=1959&year_to=1959&page=1",
    );
  });

  it("keeps Year mode open when Year is cleared to All", async () => {
    stubApi({
      "/api/rankings?year_from=1959&year_to=1959&page=1": rankings([KIND_OF_BLUE_RANKED]),
    });
    const user = renderApp("/rankings?period=year&year_from=1959&year_to=1959");
    await screen.findByText("Kind of Blue");

    await user.selectOptions(menu("Year"), "All");

    expect(await screen.findByText("Homogenic")).toBeInTheDocument();
    expect(menu("Period")).toHaveValue("year");
    expect(menu("Year")).toHaveValue("");
    expect(address()).toBe("/rankings?period=year");
  });

  it("filters by a decade in Decade mode", async () => {
    const fetchMock = stubApi({
      "/api/rankings?year_from=1990&year_to=1999&page=1": rankings([HOMOGENIC_RANKED]),
    });
    const user = renderApp("/rankings");
    await screen.findByText("Kind of Blue");
    await user.selectOptions(menu("Period"), "decade");
    await within(menu("Decade")).findByRole("option", { name: "1990s" });
    expect(optionsOf("Decade")).toEqual(["All", "1990s", "1950s"]);

    await user.selectOptions(menu("Decade"), "1990s");

    await vi.waitFor(() => expect(screen.queryByText("Kind of Blue")).not.toBeInTheDocument());
    expect(screen.getByText("Homogenic")).toBeInTheDocument();
    expect(address()).toBe("/rankings?period=decade&year_from=1990&year_to=1999");
    expect(rankingRequests(fetchMock)).toContain(
      "/api/rankings?year_from=1990&year_to=1999&page=1",
    );
  });

  it("keeps Decade mode open when Decade is cleared to All", async () => {
    stubApi({
      "/api/rankings?year_from=1990&year_to=1999&page=1": rankings([HOMOGENIC_RANKED]),
    });
    const user = renderApp("/rankings?period=decade&year_from=1990&year_to=1999");
    await screen.findByText("Homogenic");

    await user.selectOptions(menu("Decade"), "All");

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(menu("Period")).toHaveValue("decade");
    expect(menu("Decade")).toHaveValue("");
    expect(address()).toBe("/rankings?period=decade");
  });

  it.each([
    ["From year", "1959", "/api/rankings?year_from=1959&page=1"],
    ["To year", "1997", "/api/rankings?year_to=1997&page=1"],
  ])("updates the list in Year range mode when %s changes", async (name, value, url) => {
    stubApi({ [url]: rankings([KIND_OF_BLUE_RANKED]) });
    const user = renderApp("/rankings");
    await screen.findByText("Homogenic");
    await user.selectOptions(menu("Period"), "range");
    await within(menu(name)).findByRole("option", { name: value });

    await user.selectOptions(menu(name), value);

    await vi.waitFor(() => expect(screen.queryByText("Homogenic")).not.toBeInTheDocument());
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
    expect(menu("Period")).toHaveValue("range");
    expect(menu(name)).toHaveValue(value);
  });

  it.each([
    ["1990", "1999"],
    ["1997", "1997"],
  ])("stays in Year range mode when choosing %s to %s", async (from, to) => {
    stubApi({ "/api/years": json([1999, 1997, 1990, 1959]) });
    const user = renderApp("/rankings?period=range");
    await within(menu("From year")).findByRole("option", { name: from });

    await user.selectOptions(menu("From year"), from);
    await user.selectOptions(menu("To year"), to);

    expect(menu("Period")).toHaveValue("range");
    expect(menu("From year")).toHaveValue(from);
    expect(menu("To year")).toHaveValue(to);
    expect(address()).toBe(`/rankings?period=range&year_from=${from}&year_to=${to}`);
  });

  it("clears previous year bounds and page when switching Period mode", async () => {
    stubApi();
    const user = renderApp("/rankings?genre=Jazz&period=year&year_from=1959&year_to=1959&page=2");

    await user.selectOptions(menu("Period"), "decade");

    expect(menu("Period")).toHaveValue("decade");
    expect(menu("Decade")).toHaveValue("");
    expect(address()).toBe("/rankings?genre=Jazz&period=decade");
  });

  it("removes period and year bounds when switching back to All time", async () => {
    stubApi();
    const user = renderApp("/rankings?genre=Jazz&period=decade&year_from=1990&year_to=1999");

    await user.selectOptions(menu("Period"), "all");

    expect(menu("Period")).toHaveValue("all");
    expect(queryMenu("Decade")).not.toBeInTheDocument();
    expect(address()).toBe("/rankings?genre=Jazz");
  });

  it("keeps the current page when opening a Period mode without active year bounds", async () => {
    stubApi();
    const user = renderApp("/rankings?genre=Jazz&page=2");

    await user.selectOptions(menu("Period"), "year");

    expect(address()).toBe("/rankings?genre=Jazz&page=2&period=year");
  });

  it("opens the first page when a filter changes, and keeps the other values", async () => {
    stubApi();
    const user = renderApp("/rankings?genre=Jazz&year_from=1959&page=2");
    await within(menu("To year")).findByRole("option", { name: "1997" });

    await user.selectOptions(menu("To year"), "1997");

    expect(address()).toBe("/rankings?genre=Jazz&year_from=1959&period=range&year_to=1997");
  });

  it("removes a filter from the address when All is chosen", async () => {
    stubApi();
    const user = renderApp("/rankings?genre=Jazz&year_from=1959");

    await user.selectOptions(menu("Genre"), "All");

    expect(address()).toBe("/rankings?year_from=1959");
  });

  it("sends both years and shows no albums found when from year is after to year", async () => {
    const fetchMock = stubApi({
      "/api/rankings?year_from=1997&year_to=1959&page=1": rankings([]),
    });

    renderApp("/rankings?year_from=1997&year_to=1959");

    expect(await screen.findByText("No albums found")).toBeInTheDocument();
    expect(menu("Period")).toHaveValue("range");
    expect(rankingRequests(fetchMock)).toEqual([
      "/api/rankings?year_from=1997&year_to=1959&page=1",
    ]);
  });

  it("empties every control and resets Period to All time with Clear filters", async () => {
    stubApi();
    const user = renderApp("/rankings?genre=Jazz&period=range&year_from=1959&year_to=1997&page=2");

    await user.click(button("Clear filters"));

    expect(menu("Genre")).toHaveValue("");
    expect(menu("Period")).toHaveValue("all");
    expect(queryMenu("From year")).not.toBeInTheDocument();
    expect(queryMenu("To year")).not.toBeInTheDocument();
    expect(address()).toBe("/rankings");
    expect(queryButton("Clear filters")).not.toBeInTheDocument();
  });

  it("empties every control and resets Period when Rankings is clicked", async () => {
    stubApi({
      "/api/rankings?genre=Jazz&year_from=1959&year_to=1959&page=1": rankings([
        KIND_OF_BLUE_RANKED,
      ]),
    });
    const user = renderApp("/rankings?genre=Jazz&period=year&year_from=1959&year_to=1959");
    await screen.findByText("Kind of Blue");

    await user.click(screen.getByRole("link", { name: "Rankings" }));

    expect(await screen.findByText("Homogenic")).toBeInTheDocument();
    expect(menu("Genre")).toHaveValue("");
    expect(menu("Period")).toHaveValue("all");
    expect(queryMenu("Year")).not.toBeInTheDocument();
  });
});

describe("the Back button", () => {
  it("shows the same filters, Period mode and list after an album", async () => {
    stubApi({
      "/api/rankings?genre=Jazz&year_from=1950&year_to=1959&page=1": rankings([
        KIND_OF_BLUE_RANKED,
      ]),
    });
    const user = renderApp("/rankings?genre=Jazz&period=decade&year_from=1950&year_to=1959");
    await user.click(await screen.findByRole("link", { name: /Kind of Blue/ }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Kind of Blue" }),
    ).toBeInTheDocument();

    await goBack(user);

    expect(await screen.findByRole("heading", { level: 1, name: "Rankings" })).toBeInTheDocument();
    expect(menu("Genre")).toHaveValue("Jazz");
    expect(menu("Period")).toHaveValue("decade");
    expect(menu("Decade")).toHaveValue("1950s");
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryByText("Homogenic")).not.toBeInTheDocument();
  });

  it("restores the previous Period mode and value", async () => {
    stubApi();
    const user = renderApp("/rankings?period=year&year_from=1959&year_to=1959");
    await user.selectOptions(menu("Period"), "decade");
    expect(menu("Period")).toHaveValue("decade");

    await goBack(user);

    expect(menu("Period")).toHaveValue("year");
    expect(menu("Year")).toHaveValue("1959");
  });

  it("restores the filter before the last one", async () => {
    stubApi();
    const user = renderApp("/rankings?genre=Jazz");
    await screen.findByRole("option", { name: "Electronic" });
    await user.selectOptions(menu("Genre"), "Electronic");
    expect(menu("Genre")).toHaveValue("Electronic");

    await goBack(user);

    expect(menu("Genre")).toHaveValue("Jazz");
  });

  it("restores the filters and Period mode after Clear filters", async () => {
    stubApi();
    const user = renderApp("/rankings?genre=Jazz&period=range&year_from=1959");
    await user.click(button("Clear filters"));
    expect(menu("Genre")).toHaveValue("");
    expect(menu("Period")).toHaveValue("all");

    await goBack(user);

    expect(menu("Genre")).toHaveValue("Jazz");
    expect(menu("Period")).toHaveValue("range");
    expect(menu("From year")).toHaveValue("1959");
  });
});

describe("ranked list", () => {
  it("renders an ordered list where each row links to the album and hides ranking_score", async () => {
    stubApi({ "/api/rankings": rankings([KIND_OF_BLUE_RANKED, HOMOGENIC_RANKED]) });

    renderApp("/rankings");

    const orderedList = await within(screen.getByRole("main")).findByRole("list");
    expect(orderedList.tagName).toBe("OL");
    const items = within(orderedList).getAllByRole("listitem");
    expect(items).toHaveLength(2);

    const firstLink = within(items[0]).getByRole("link");
    expect(firstLink).toHaveAttribute("href", "/albums/1");
    expect(within(firstLink).getByText("#1")).toBeInTheDocument();
    expect(within(firstLink).getByRole("img", { name: "Cover of Kind of Blue" })).toHaveAttribute(
      "src",
      "https://example.com/kind-of-blue.jpg",
    );
    expect(within(firstLink).getByText("Kind of Blue")).toBeInTheDocument();
    expect(within(firstLink).getByText("Miles Davis")).toBeInTheDocument();
    expect(within(firstLink).getByText("1959")).toBeInTheDocument();
    expect(within(firstLink).getByText("Jazz")).toBeInTheDocument();
    expect(within(firstLink).getByText("★ 4.3 (12 ratings)")).toBeInTheDocument();

    const secondLink = within(items[1]).getByRole("link");
    expect(secondLink).toHaveAttribute("href", "/albums/2");
    expect(within(secondLink).getByText("#2")).toBeInTheDocument();
    expect(within(secondLink).getByText("★ 4.5 (1 rating)")).toBeInTheDocument();

    expect(screen.getByRole("main")).not.toHaveTextContent("4.06");
    expect(screen.getByRole("main")).not.toHaveTextContent("3.67");
  });

  it("shows the rank position from the API on later pages", async () => {
    stubApi({
      "/api/rankings": rankings([{ ...KIND_OF_BLUE_RANKED, position: 21 }], { total: 21, page: 2 }),
    });

    renderApp("/rankings?page=2");

    expect(await screen.findByText("#21")).toBeInTheDocument();
  });

  it("leaves out a missing year and empty genres, and has a vinyl for a missing cover", async () => {
    const item: RankingItem = {
      position: 1,
      album: { ...HOMOGENIC, year: null, genres: [], cover_url: null, average_rating: 4 },
      ranking_score: 3.5,
      rating_count: 1,
    };
    stubApi({ "/api/rankings": rankings([item]) });

    renderApp("/rankings");

    const link = await screen.findByRole("link", { name: /Homogenic/ });
    expect(within(link).getByRole("img", { name: "No cover" })).toBeInTheDocument();
    expect(within(link).getByText("★ 4 (1 rating)")).toBeInTheDocument();
    expect(link).not.toHaveTextContent("1997");
    expect(link).not.toHaveTextContent("Electronic");
  });

  it("has a vinyl when the cover does not load", async () => {
    stubApi({ "/api/rankings": rankings([KIND_OF_BLUE_RANKED]) });
    renderApp("/rankings");

    fireEvent.error(await screen.findByRole("img", { name: "Cover of Kind of Blue" }));

    expect(within(list()).getByRole("img", { name: "No cover" })).toBeInTheDocument();
  });
});

describe("pages", () => {
  it.each([
    [
      "Next",
      "/rankings?genre=Jazz",
      "Page 1 of 5",
      "Page 2 of 5",
      "Homogenic",
      "/rankings?genre=Jazz&page=2",
    ],
    [
      "Previous",
      "/rankings?genre=Jazz&page=2",
      "Page 2 of 5",
      "Page 1 of 5",
      "Kind of Blue",
      "/rankings?genre=Jazz",
    ],
  ])(
    "open with %s, which keeps the filters",
    async (name, path, oldPage, newPage, title, newPath) => {
      stubApi({
        "/api/rankings?genre=Jazz&page=1": rankings([KIND_OF_BLUE_RANKED], { total: 100, page: 1 }),
        "/api/rankings?genre=Jazz&page=2": rankings([HOMOGENIC_RANKED], { total: 100, page: 2 }),
      });
      const user = renderApp(path);
      await screen.findByText(oldPage);

      await user.click(button(name));

      expect(await screen.findByText(newPage)).toBeInTheDocument();
      expect(screen.getByText(title)).toBeInTheDocument();
      expect(address()).toBe(newPath);
    },
  );

  it.each([
    ["Previous", "first", 1, "/rankings?page=1"],
    ["Next", "last", 5, "/rankings?page=5"],
  ])("do not change when %s is clicked on the %s one", async (name, _position, page, path) => {
    stubApi({ "/api/rankings": rankings([KIND_OF_BLUE_RANKED], { total: 100, page }) });
    const user = renderApp(path);
    await screen.findByText(`Page ${page} of 5`);

    await user.click(button(name));

    expect(button(name)).toHaveAttribute("aria-disabled", "true");
    expect(button(name)).toHaveFocus();
    expect(address()).toBe(path);
  });

  it("keep the keyboard focus on Next when the page changes", async () => {
    stubApi({
      "/api/rankings?page=1": rankings([KIND_OF_BLUE_RANKED], { total: 100, page: 1 }),
      "/api/rankings?page=2": rankings([HOMOGENIC_RANKED], { total: 100, page: 2 }),
    });
    const user = renderApp("/rankings");
    await screen.findByText("Page 1 of 5");

    await user.click(button("Next"));

    expect(await screen.findByText("Page 2 of 5")).toBeInTheDocument();
    expect(button("Next")).toHaveFocus();
  });

  it.each([
    [20, 0],
    [21, 2],
  ])("with %i albums in total have %i buttons", async (total, count) => {
    stubApi({ "/api/rankings": rankings([KIND_OF_BLUE_RANKED], { total }) });

    renderApp("/rankings");

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryAllByRole("button", { name: /^(Previous|Next)$/ })).toHaveLength(count);
  });

  it("do not change when Next is clicked while the rankings are faded", async () => {
    stubApi({
      "/api/rankings?page=1": rankings([HOMOGENIC_RANKED], { total: 100 }),
      "/api/rankings?genre=Jazz&page=1": after(5000, rankings([KIND_OF_BLUE_RANKED])),
    });
    const user = renderApp("/rankings");
    await screen.findByText("Page 1 of 5");
    await screen.findByRole("option", { name: "Jazz" });
    await user.selectOptions(menu("Genre"), "Jazz");
    expect(list()).toHaveAttribute("aria-busy", "true");

    await user.click(button("Next"));

    expect(button("Next")).toHaveAttribute("aria-disabled", "true");
    expect(address()).toBe("/rankings?genre=Jazz");
  });

  it.each([
    ["Next", "/rankings", "Page 1 of 5", "Page 2 of 5"],
    ["Previous", "/rankings?page=2", "Page 2 of 5", "Page 1 of 5"],
  ])("scroll to the top of the list with %s", async (name, path, oldPage, newPage) => {
    const scrollIntoView = vi.spyOn(Element.prototype, "scrollIntoView");
    stubApi({
      "/api/rankings?page=1": rankings([KIND_OF_BLUE_RANKED], { total: 100, page: 1 }),
      "/api/rankings?page=2": rankings([HOMOGENIC_RANKED], { total: 100, page: 2 }),
    });
    const user = renderApp(path);
    await screen.findByText(oldPage);

    await user.click(button(name));

    expect(await screen.findByText(newPage)).toBeInTheDocument();
    expect(scrollIntoView).toHaveBeenCalledTimes(1);
    expect(scrollIntoView.mock.contexts[0]).toContainElement(list());
  });

  it("do not scroll when a filter is chosen", async () => {
    const scrollIntoView = vi.spyOn(Element.prototype, "scrollIntoView");
    stubApi({ "/api/rankings?genre=Jazz&page=1": rankings([KIND_OF_BLUE_RANKED]) });
    const user = renderApp("/rankings");
    await screen.findByText("Homogenic");
    await screen.findByRole("option", { name: "Jazz" });

    await user.selectOptions(menu("Genre"), "Jazz");

    await vi.waitFor(() => expect(screen.queryByText("Homogenic")).not.toBeInTheDocument());
    expect(scrollIntoView).not.toHaveBeenCalled();
  });
});

describe("Discogs credit", () => {
  it("links to Discogs when albums are listed", async () => {
    stubApi();

    renderApp("/rankings");

    expect(await screen.findByRole("link", { name: "Data provided by Discogs." })).toHaveAttribute(
      "href",
      "https://www.discogs.com",
    );
  });

  it("is absent when no album is listed", async () => {
    stubApi({ "/api/rankings": rankings([]) });

    renderApp("/rankings");

    expect(await screen.findByText("No rated albums yet")).toBeInTheDocument();
    expect(screen.queryByText("Data provided by Discogs.")).not.toBeInTheDocument();
  });
});

describe("loading, empty lists and errors", () => {
  it("shows that the rankings are loading until the first answer arrives", () => {
    stubApi({ "/api/rankings": after(5000, rankings([KIND_OF_BLUE_RANKED])) });

    renderApp("/rankings");

    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });

  it("replaces the loading message with the rankings when the first answer arrives", async () => {
    stubApi({ "/api/rankings": after(5000, rankings([KIND_OF_BLUE_RANKED])) });
    renderApp("/rankings");

    await advance(5000);

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
  });

  // The page opens on `first`; "Back" leads to `second`, whatever the value that changes.
  const NEW_LISTS: [name: string, first: string, second: string, url: string][] = [
    ["filter", "/rankings", "/rankings?genre=Jazz", "/api/rankings?genre=Jazz&page=1"],
    ["page", "/rankings", "/rankings?page=2", "/api/rankings?page=2"],
  ];

  it.each(NEW_LISTS)(
    "keeps the old rankings, faded, while a new %s loads",
    async (_name, first, second, url) => {
      stubApi({
        "/api/rankings?page=1": rankings([HOMOGENIC_RANKED]),
        [url]: after(5000, rankings([KIND_OF_BLUE_RANKED])),
      });
      const user = renderApp(second, first);
      await screen.findByText("Homogenic");
      expect(list()).toHaveAttribute("aria-busy", "false");
      expect(list()).not.toHaveClass("opacity-60");

      await goBack(user);

      expect(screen.getByText("Homogenic")).toBeInTheDocument();
      expect(list()).toHaveAttribute("aria-busy", "true");
      expect(list()).toHaveClass("opacity-60");
    },
  );

  it.each(NEW_LISTS)(
    "shows the new rankings, not faded, once a new %s loads",
    async (_name, first, second, url) => {
      stubApi({
        "/api/rankings?page=1": rankings([HOMOGENIC_RANKED]),
        [url]: after(5000, rankings([KIND_OF_BLUE_RANKED])),
      });
      const user = renderApp(second, first);
      await screen.findByText("Homogenic");
      await goBack(user);

      await advance(5000);

      expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
      expect(screen.queryByText("Homogenic")).not.toBeInTheDocument();
      expect(list()).toHaveAttribute("aria-busy", "false");
      expect(list()).not.toHaveClass("opacity-60");
    },
  );

  it("says loading, not that nothing was found, after a filter without albums", async () => {
    stubApi({
      "/api/rankings?genre=Jazz&page=1": rankings([]),
      "/api/rankings?page=1": after(5000, rankings([KIND_OF_BLUE_RANKED])),
    });
    const user = renderApp("/rankings?genre=Jazz");
    await screen.findByText("No albums found");

    await user.click(button("Clear filters"));

    expect(screen.getByText("Loading…")).toBeInTheDocument();
    expect(screen.queryByText("No rated albums yet")).not.toBeInTheDocument();
  });

  it("says that no album matches, also on a later page", async () => {
    stubApi({ "/api/rankings": rankings([], { page: 3 }) });

    renderApp("/rankings?genre=Jazz&page=3");

    expect(await screen.findByText("No albums found")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Clear filters" })).toHaveLength(1);
  });

  it("says that no rated albums exist yet, also on a later page", async () => {
    stubApi({ "/api/rankings": rankings([], { page: 2 }) });

    renderApp("/rankings?page=2");

    expect(await screen.findByText("No rated albums yet")).toBeInTheDocument();
    expect(queryButton("Clear filters")).not.toBeInTheDocument();
  });

  it.each([
    ["/rankings?genre=Jazz&page=99", "/rankings?genre=Jazz"],
    ["/rankings?page=99", "/rankings"],
  ])("offers the first page on %s, after the last one", async (path, firstPage) => {
    stubApi({ "/api/rankings": rankings([], { total: 100, page: 99 }) });

    renderApp(path);

    expect(await screen.findByText("No albums on this page")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to the first page" })).toHaveAttribute(
      "href",
      firstPage,
    );
    expect(queryButton("Previous")).not.toBeInTheDocument();
    expect(queryButton("Next")).not.toBeInTheDocument();
  });

  it.each([
    ["a 500", serverError],
    ["no answer", noAnswer],
  ])("offers to try again after %s", async (_name, answer) => {
    const answers = { "/api/rankings": answer };
    stubApi(answers);
    const user = renderApp("/rankings");
    await waitForRetries();
    expect(
      screen.getByRole("heading", { name: "Could not load the rankings" }),
    ).toBeInTheDocument();

    answers["/api/rankings"] = rankings([KIND_OF_BLUE_RANKED]);
    await user.click(button("Try again"));

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryByText("Could not load the rankings")).not.toBeInTheDocument();
  });

  it("replaces the old rankings with the error when a new filter fails", async () => {
    stubApi({ "/api/rankings?genre=Jazz&page=1": serverError });
    const user = renderApp("/rankings");
    await screen.findByText("Homogenic");
    await screen.findByRole("option", { name: "Jazz" });

    await user.selectOptions(menu("Genre"), "Jazz");
    await waitForRetries();

    expect(
      screen.getByRole("heading", { name: "Could not load the rankings" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Homogenic")).not.toBeInTheDocument();
  });

  it("keeps the rankings when the same list is requested again and fails", async () => {
    const answers = { "/api/rankings": rankings([KIND_OF_BLUE_RANKED]) };
    const fetchMock = stubApi(answers);
    renderApp("/rankings");
    await screen.findByText("Kind of Blue");

    answers["/api/rankings"] = serverError;
    await comeBackToTab();
    await waitForRetries();

    expect(rankingRequests(fetchMock)).toHaveLength(5);
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
    expect(list()).toHaveAttribute("aria-busy", "false");
    expect(screen.queryByText("Could not load the rankings")).not.toBeInTheDocument();
  });
});
