import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation, useNavigate } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AlbumDetail, AlbumSummary } from "../api/albums";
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
  average_rating: null,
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

/** One page of the album list. `total` is the number of albums in all the pages. */
function albums(items: AlbumSummary[], { total = items.length, page = 1 } = {}): Answer {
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
    "/api/albums": albums([HOMOGENIC, KIND_OF_BLUE]),
    "/api/albums/1": json(KIND_OF_BLUE_DETAIL),
    "/api/rankings": albums([]),
    "/api/genres": json(["Electronic", "Jazz"]),
    "/api/labels": json(["Blue Note", "Columbia"]),
    "/api/years": json([1997, 1959]),
  };
  const fetchMock = vi.fn((url: string) => {
    const path = url.split("?")[0];
    return (answers[url] ?? answers[path] ?? defaults[path] ?? noAnswer)();
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** The addresses of the album lists that the page requested, in order. */
function listRequests(fetchMock: ReturnType<typeof stubApi>) {
  return fetchMock.mock.calls.map(([url]) => url).filter((url) => url.startsWith("/api/albums?"));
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

function searchBox() {
  return screen.getByRole("searchbox", { name: "Search" });
}

function menu(name: string) {
  return screen.getByRole("combobox", { name });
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

function grid() {
  return within(screen.getByRole("main")).getByRole("list");
}

async function advance(ms: number) {
  await act(() => vi.advanceTimersByTimeAsync(ms));
}

/** The text is sent 300 ms after the last key. */
async function waitForTypingPause() {
  await advance(300);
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
  it("have a label, a hint and the values in use", async () => {
    stubApi();

    renderApp("/");

    expect(await screen.findByRole("option", { name: "Jazz" })).toBeInTheDocument();
    expect(searchBox()).toHaveAttribute("placeholder", "Title or artist");
    expect(optionsOf("Genre")).toEqual(["All", "Electronic", "Jazz"]);
    expect(optionsOf("Year")).toEqual(["All", "1997", "1959"]);
    expect(optionsOf("Label")).toEqual(["All", "Blue Note", "Columbia"]);
  });

  it("show the search and the filters of the address, which are the ones requested", async () => {
    const fetchMock = stubApi();

    renderApp("/?q=miles&genre=Jazz&year=1959&label=Columbia&page=2");

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(searchBox()).toHaveValue("miles");
    expect(menu("Genre")).toHaveValue("Jazz");
    expect(menu("Year")).toHaveValue("1959");
    expect(menu("Label")).toHaveValue("Columbia");
    expect(listRequests(fetchMock)).toEqual([
      "/api/albums?q=miles&genre=Jazz&year=1959&label=Columbia&page=2",
    ]);
  });

  it("has only All in a menu whose values cannot be loaded", async () => {
    stubApi({ "/api/genres": serverError });

    renderApp("/");
    await waitForRetries();

    expect(optionsOf("Genre")).toEqual(["All"]);
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
  });

  it("keeps the genre of the address selected when the genres cannot be loaded", async () => {
    stubApi({ "/api/genres": serverError });

    renderApp("/?genre=Jazz");
    await waitForRetries();

    expect(optionsOf("Genre")).toEqual(["All", "Jazz"]);
    expect(menu("Genre")).toHaveValue("Jazz");
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
  });

  it("shows a genre that no album has as selected", async () => {
    stubApi({ "/api/albums?genre=jazz&page=1": albums([]) });

    renderApp("/?genre=jazz");

    expect(await screen.findByText("No albums found")).toBeInTheDocument();
    expect(menu("Genre")).toHaveValue("jazz");
  });

  it.each(["/?page=abc", "/?page=0", "/?year=abc"])(
    "ignore the wrong number in %s",
    async (path) => {
      const fetchMock = stubApi();

      renderApp(path);

      expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
      expect(menu("Year")).toHaveValue("");
      expect(listRequests(fetchMock)).toEqual(["/api/albums?page=1"]);
    },
  );
});

describe("search and filters", () => {
  it("sends one request for the whole word after a pause in typing", async () => {
    const fetchMock = stubApi({ "/api/albums?q=miles&page=1": albums([KIND_OF_BLUE]) });
    const user = renderApp("/");
    await screen.findByText("Homogenic");
    fetchMock.mockClear();

    await user.type(searchBox(), "miles");
    await waitForTypingPause();

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryByText("Homogenic")).not.toBeInTheDocument();
    expect(listRequests(fetchMock)).toEqual(["/api/albums?q=miles&page=1"]);
    expect(address()).toBe("/?q=miles");
  });

  it("lists every album when only spaces are typed", async () => {
    const fetchMock = stubApi();
    const user = renderApp("/");
    await screen.findByText("Homogenic");

    await user.type(searchBox(), "   ");
    await waitForTypingPause();

    expect(screen.getByText("Homogenic")).toBeInTheDocument();
    expect(searchBox()).toHaveValue("   ");
    expect(queryButton("Clear filters")).not.toBeInTheDocument();
    expect(listRequests(fetchMock)).toEqual(["/api/albums?page=1"]);
  });

  it("keeps a space typed after a word", async () => {
    stubApi();
    const user = renderApp("/");

    await user.type(searchBox(), "miles ");
    await waitForTypingPause();
    await user.type(searchBox(), "davis");

    expect(searchBox()).toHaveValue("miles davis");
  });

  it("keeps a letter typed while the address is changing", async () => {
    stubApi();
    renderApp("/");
    await screen.findByText("Homogenic");
    fireEvent.change(searchBox(), { target: { value: "mil" } });

    // In one `act`, the letter arrives after the address changed and before the page shows it.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300);
      fireEvent.change(searchBox(), { target: { value: "mile" } });
    });

    expect(searchBox()).toHaveValue("mile");
    await waitForTypingPause();
    expect(address()).toBe("/?q=mile");
  });

  it("removes the search from the address when the box is emptied", async () => {
    stubApi();
    const user = renderApp("/?q=miles&genre=Jazz&page=2");

    await user.clear(searchBox());
    await waitForTypingPause();

    expect(address()).toBe("/?genre=Jazz");
  });

  it.each([
    ["Genre", "Jazz", "/api/albums?genre=Jazz&page=1"],
    ["Year", "1959", "/api/albums?year=1959&page=1"],
    ["Label", "Blue Note", "/api/albums?label=Blue+Note&page=1"],
  ])("updates the list when the %s menu changes", async (name, value, url) => {
    stubApi({ [url]: albums([KIND_OF_BLUE]) });
    const user = renderApp("/");
    await screen.findByText("Homogenic");
    await screen.findByRole("option", { name: value });

    await user.selectOptions(menu(name), value);

    await vi.waitFor(() => expect(screen.queryByText("Homogenic")).not.toBeInTheDocument());
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
    expect(menu(name)).toHaveValue(value);
  });

  it("opens the first page when a filter changes, and keeps the other values", async () => {
    stubApi();
    const user = renderApp("/?q=miles&genre=Jazz&page=2");
    await screen.findByRole("option", { name: "1959" });

    await user.selectOptions(menu("Year"), "1959");

    expect(address()).toBe("/?q=miles&genre=Jazz&year=1959");
  });

  it("removes a filter from the address when All is chosen", async () => {
    stubApi();
    const user = renderApp("/?q=miles&genre=Jazz");

    await user.selectOptions(menu("Genre"), "All");

    expect(address()).toBe("/?q=miles");
  });

  it("keeps the text not sent yet when a filter is chosen", async () => {
    stubApi();
    const user = renderApp("/");
    await screen.findByRole("option", { name: "Jazz" });

    await user.type(searchBox(), "miles");
    await user.selectOptions(menu("Genre"), "Jazz");

    expect(new URLSearchParams(address()?.slice(2)).get("q")).toBe("miles");
    expect(new URLSearchParams(address()?.slice(2)).get("genre")).toBe("Jazz");
    expect(searchBox()).toHaveValue("miles");
  });

  it("empties every control with Clear filters", async () => {
    stubApi();
    const user = renderApp("/?q=miles&genre=Jazz&year=1959&label=Columbia&page=2");

    await user.click(button("Clear filters"));

    expect(searchBox()).toHaveValue("");
    expect(menu("Genre")).toHaveValue("");
    expect(menu("Year")).toHaveValue("");
    expect(menu("Label")).toHaveValue("");
    expect(address()).toBe("/");
    expect(queryButton("Clear filters")).not.toBeInTheDocument();
  });

  it("empties every control and lists every album when Catalogue is clicked", async () => {
    stubApi({ "/api/albums?q=miles&genre=Jazz&page=1": albums([KIND_OF_BLUE]) });
    const user = renderApp("/?q=miles&genre=Jazz");
    await screen.findByText("Kind of Blue");

    await user.click(screen.getByRole("link", { name: "Catalogue" }));

    expect(await screen.findByText("Homogenic")).toBeInTheDocument();
    expect(searchBox()).toHaveValue("");
    expect(menu("Genre")).toHaveValue("");
  });

  it("forgets the text not sent yet when Catalogue is clicked", async () => {
    const fetchMock = stubApi();
    const user = renderApp("/");

    await user.type(searchBox(), "miles");
    await user.click(screen.getByRole("link", { name: "Catalogue" }));
    await waitForTypingPause();

    expect(searchBox()).toHaveValue("");
    expect(address()).toBe("/");
    expect(listRequests(fetchMock)).toEqual(["/api/albums?page=1"]);
  });
});

describe("the Back button", () => {
  it("shows the same search and list after an album", async () => {
    stubApi({ "/api/albums?q=miles&page=1": albums([KIND_OF_BLUE]) });
    const user = renderApp("/?q=miles");
    await user.click(await screen.findByRole("link", { name: /Kind of Blue/ }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Kind of Blue" }),
    ).toBeInTheDocument();

    await goBack(user);

    expect(await screen.findByRole("heading", { level: 1, name: "Catalogue" })).toBeInTheDocument();
    expect(searchBox()).toHaveValue("miles");
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryByText("Homogenic")).not.toBeInTheDocument();
  });

  it("skips the half-typed words", async () => {
    stubApi();
    const user = renderApp("/rankings", "/");
    await user.type(searchBox(), "mil");
    await waitForTypingPause();
    expect(address()).toBe("/?q=mil");
    await user.type(searchBox(), "es");
    await waitForTypingPause();
    expect(address()).toBe("/?q=miles");

    await goBack(user);

    expect(address()).toBe("/rankings");
  });

  it("restores the filter before the last one", async () => {
    stubApi();
    const user = renderApp("/?genre=Jazz");
    await screen.findByRole("option", { name: "Electronic" });
    await user.selectOptions(menu("Genre"), "Electronic");
    expect(menu("Genre")).toHaveValue("Electronic");

    await goBack(user);

    expect(menu("Genre")).toHaveValue("Jazz");
  });

  it("restores the search and the filters after Clear filters", async () => {
    stubApi();
    const user = renderApp("/?q=miles&genre=Jazz");
    await user.click(button("Clear filters"));
    expect(searchBox()).toHaveValue("");

    await goBack(user);

    expect(searchBox()).toHaveValue("miles");
    expect(menu("Genre")).toHaveValue("Jazz");
  });

  it("restores a typed search after Clear filters", async () => {
    stubApi();
    const user = renderApp("/");
    await user.type(searchBox(), "miles");
    await waitForTypingPause();
    await user.click(button("Clear filters"));
    expect(searchBox()).toHaveValue("");

    await goBack(user);

    expect(searchBox()).toHaveValue("miles");
  });

  it("puts the search of the address before in the box", async () => {
    stubApi();
    const user = renderApp("/?q=bjork", "/?q=miles");

    await goBack(user);
    await waitForTypingPause();

    expect(searchBox()).toHaveValue("bjork");
    expect(address()).toBe("/?q=bjork");
  });
});

describe("album", () => {
  it("is one link with the cover, title, artist, year and rating", async () => {
    stubApi({ "/api/albums": albums([KIND_OF_BLUE]) });

    renderApp("/");

    const link = await screen.findByRole("link", { name: /Kind of Blue/ });
    expect(link).toHaveAttribute("href", "/albums/1");
    expect(within(grid()).getAllByRole("link")).toEqual([link]);
    expect(within(link).getByRole("img", { name: "Cover of Kind of Blue" })).toHaveAttribute(
      "src",
      "https://example.com/kind-of-blue.jpg",
    );
    expect(within(link).getByText("Kind of Blue")).toBeInTheDocument();
    expect(within(link).getByText("Miles Davis")).toBeInTheDocument();
    expect(within(link).getByText("1959")).toBeInTheDocument();
    expect(within(link).getByText("★ 4.3")).toBeInTheDocument();
  });

  it("leaves out a missing year and rating, and has a vinyl for a missing cover", async () => {
    const album = { ...HOMOGENIC, year: null, average_rating: null, cover_url: null };
    stubApi({ "/api/albums": albums([album]) });

    renderApp("/");

    const link = await screen.findByRole("link", { name: /Homogenic/ });
    expect(link).toHaveTextContent(/^HomogenicBjörk$/);
    expect(within(link).getByRole("img", { name: "No cover" })).toBeInTheDocument();
  });

  it("has a vinyl when the cover does not load", async () => {
    stubApi({ "/api/albums": albums([KIND_OF_BLUE]) });
    renderApp("/");

    fireEvent.error(await screen.findByRole("img", { name: "Cover of Kind of Blue" }));

    expect(within(grid()).getByRole("img", { name: "No cover" })).toBeInTheDocument();
  });
});

describe("pages", () => {
  it.each([
    ["Next", "/?q=a", "Page 1 of 5", "Page 2 of 5", "Kind of Blue", "/?q=a&page=2"],
    ["Previous", "/?q=a&page=2", "Page 2 of 5", "Page 1 of 5", "Homogenic", "/?q=a"],
  ])(
    "open with %s, which keeps the search",
    async (name, path, oldPage, newPage, title, newPath) => {
      stubApi({
        "/api/albums?q=a&page=1": albums([HOMOGENIC], { total: 100, page: 1 }),
        "/api/albums?q=a&page=2": albums([KIND_OF_BLUE], { total: 100, page: 2 }),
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
    ["Previous", "first", 1, "/?page=1"],
    ["Next", "last", 5, "/?page=5"],
  ])("do not change when %s is clicked on the %s one", async (name, _position, page, path) => {
    stubApi({ "/api/albums": albums([KIND_OF_BLUE], { total: 100, page }) });
    const user = renderApp(path);
    await screen.findByText(`Page ${page} of 5`);

    await user.click(button(name));

    expect(button(name)).toHaveAttribute("aria-disabled", "true");
    expect(button(name)).toHaveFocus();
    expect(address()).toBe(path);
  });

  it("keep the keyboard focus on Next when the page changes", async () => {
    stubApi({
      "/api/albums?page=1": albums([HOMOGENIC], { total: 100, page: 1 }),
      "/api/albums?page=2": albums([KIND_OF_BLUE], { total: 100, page: 2 }),
    });
    const user = renderApp("/");
    await screen.findByText("Page 1 of 5");

    await user.click(button("Next"));

    expect(await screen.findByText("Page 2 of 5")).toBeInTheDocument();
    expect(button("Next")).toHaveFocus();
  });

  it.each([
    [20, 0],
    [21, 2],
  ])("with %i albums in total have %i buttons", async (total, count) => {
    stubApi({ "/api/albums": albums([KIND_OF_BLUE], { total }) });

    renderApp("/");

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryAllByRole("button", { name: /^(Previous|Next)$/ })).toHaveLength(count);
  });

  it("start again from the first one when Next is clicked before the text is sent", async () => {
    const fetchMock = stubApi({ "/api/albums": albums([KIND_OF_BLUE], { total: 100, page: 2 }) });
    const user = renderApp("/?page=2");
    await screen.findByText("Page 2 of 5");
    fetchMock.mockClear();

    await user.type(searchBox(), "miles");
    await user.click(button("Next"));
    await waitForTypingPause();

    expect(address()).toBe("/?q=miles");
    expect(searchBox()).toHaveValue("miles");
    expect(listRequests(fetchMock)).toEqual(["/api/albums?q=miles&page=1"]);
  });

  it("do not change when Next is clicked while the albums are faded", async () => {
    stubApi({
      "/api/albums?page=1": albums([HOMOGENIC], { total: 100 }),
      "/api/albums?genre=Jazz&page=1": after(5000, albums([KIND_OF_BLUE])),
    });
    const user = renderApp("/");
    await screen.findByText("Page 1 of 5");
    await screen.findByRole("option", { name: "Jazz" });
    await user.selectOptions(menu("Genre"), "Jazz");
    expect(grid()).toHaveAttribute("aria-busy", "true");

    await user.click(button("Next"));

    expect(button("Next")).toHaveAttribute("aria-disabled", "true");
    expect(address()).toBe("/?genre=Jazz");
  });

  it.each([
    ["Next", "/", "Page 1 of 5", "Page 2 of 5"],
    ["Previous", "/?page=2", "Page 2 of 5", "Page 1 of 5"],
  ])("scroll to the top of the list with %s", async (name, path, oldPage, newPage) => {
    const scrollIntoView = vi.spyOn(Element.prototype, "scrollIntoView");
    stubApi({
      "/api/albums?page=1": albums([HOMOGENIC], { total: 100, page: 1 }),
      "/api/albums?page=2": albums([KIND_OF_BLUE], { total: 100, page: 2 }),
    });
    const user = renderApp(path);
    await screen.findByText(oldPage);

    await user.click(button(name));

    expect(await screen.findByText(newPage)).toBeInTheDocument();
    expect(scrollIntoView).toHaveBeenCalledTimes(1);
    expect(scrollIntoView.mock.contexts[0]).toContainElement(grid());
  });

  it("do not scroll when the user types", async () => {
    const scrollIntoView = vi.spyOn(Element.prototype, "scrollIntoView");
    stubApi({ "/api/albums?q=miles&page=1": albums([KIND_OF_BLUE]) });
    const user = renderApp("/");
    await screen.findByText("Homogenic");

    await user.type(searchBox(), "miles");
    await waitForTypingPause();

    await vi.waitFor(() => expect(screen.queryByText("Homogenic")).not.toBeInTheDocument());
    expect(scrollIntoView).not.toHaveBeenCalled();
  });

  it("do not scroll when a filter is chosen", async () => {
    const scrollIntoView = vi.spyOn(Element.prototype, "scrollIntoView");
    stubApi({ "/api/albums?genre=Jazz&page=1": albums([KIND_OF_BLUE]) });
    const user = renderApp("/");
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

    renderApp("/");

    expect(await screen.findByRole("link", { name: "Data provided by Discogs." })).toHaveAttribute(
      "href",
      "https://www.discogs.com",
    );
  });

  it("is absent when no album is listed", async () => {
    stubApi({ "/api/albums": albums([]) });

    renderApp("/");

    expect(await screen.findByText("The catalogue is empty")).toBeInTheDocument();
    expect(screen.queryByText("Data provided by Discogs.")).not.toBeInTheDocument();
  });
});

describe("loading, empty lists and errors", () => {
  it("shows that the albums are loading until the first answer arrives", () => {
    stubApi({ "/api/albums": after(5000, albums([KIND_OF_BLUE])) });

    renderApp("/");

    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });

  it("replaces the loading message with the albums when the first answer arrives", async () => {
    stubApi({ "/api/albums": after(5000, albums([KIND_OF_BLUE])) });
    renderApp("/");

    await advance(5000);

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
  });

  // The page opens on `first`; "Back" leads to `second`, whatever the value that changes.
  const NEW_LISTS: [name: string, first: string, second: string, url: string][] = [
    ["search", "/", "/?q=miles", "/api/albums?q=miles&page=1"],
    ["filter", "/", "/?genre=Jazz", "/api/albums?genre=Jazz&page=1"],
    ["page", "/", "/?page=2", "/api/albums?page=2"],
  ];

  it.each(NEW_LISTS)(
    "keeps the old albums, faded, while a new %s loads",
    async (_name, first, second, url) => {
      stubApi({
        "/api/albums?page=1": albums([HOMOGENIC]),
        [url]: after(5000, albums([KIND_OF_BLUE])),
      });
      const user = renderApp(second, first);
      await screen.findByText("Homogenic");
      expect(grid()).toHaveAttribute("aria-busy", "false");
      expect(grid()).not.toHaveClass("opacity-60");

      await goBack(user);

      expect(screen.getByText("Homogenic")).toBeInTheDocument();
      expect(grid()).toHaveAttribute("aria-busy", "true");
      expect(grid()).toHaveClass("opacity-60");
    },
  );

  it.each(NEW_LISTS)(
    "shows the new albums, not faded, once a new %s loads",
    async (_name, first, second, url) => {
      stubApi({
        "/api/albums?page=1": albums([HOMOGENIC]),
        [url]: after(5000, albums([KIND_OF_BLUE])),
      });
      const user = renderApp(second, first);
      await screen.findByText("Homogenic");
      await goBack(user);

      await advance(5000);

      expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
      expect(screen.queryByText("Homogenic")).not.toBeInTheDocument();
      expect(grid()).toHaveAttribute("aria-busy", "false");
      expect(grid()).not.toHaveClass("opacity-60");
    },
  );

  it("says loading, not that nothing was found, after a search without albums", async () => {
    stubApi({
      "/api/albums?q=zzz&page=1": albums([]),
      "/api/albums?page=1": after(5000, albums([KIND_OF_BLUE])),
    });
    const user = renderApp("/?q=zzz");
    await screen.findByText("No albums found");

    await user.click(button("Clear filters"));

    expect(screen.getByText("Loading…")).toBeInTheDocument();
    expect(screen.queryByText("The catalogue is empty")).not.toBeInTheDocument();
  });

  it("says that no album matches, also on a later page", async () => {
    stubApi({ "/api/albums": albums([], { page: 3 }) });

    renderApp("/?q=zzz&page=3");

    expect(await screen.findByText("No albums found")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Clear filters" })).toHaveLength(1);
  });

  it("says that the catalogue is empty, also on a later page", async () => {
    stubApi({ "/api/albums": albums([], { page: 2 }) });

    renderApp("/?page=2");

    expect(await screen.findByText("The catalogue is empty")).toBeInTheDocument();
    expect(queryButton("Clear filters")).not.toBeInTheDocument();
  });

  it.each([
    ["/?q=miles&page=99", "/?q=miles"],
    ["/?page=99", "/"],
  ])("offers the first page on %s, after the last one", async (path, firstPage) => {
    stubApi({ "/api/albums": albums([], { total: 100, page: 99 }) });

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
    const answers = { "/api/albums": answer };
    stubApi(answers);
    const user = renderApp("/");
    await waitForRetries();
    expect(screen.getByRole("heading", { name: "Could not load the albums" })).toBeInTheDocument();

    answers["/api/albums"] = albums([KIND_OF_BLUE]);
    await user.click(button("Try again"));

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
    expect(screen.queryByText("Could not load the albums")).not.toBeInTheDocument();
  });

  it("replaces the old albums with the error when a new search fails", async () => {
    stubApi({ "/api/albums?q=miles&page=1": serverError });
    const user = renderApp("/");
    await screen.findByText("Homogenic");

    await user.type(searchBox(), "miles");
    await waitForTypingPause();
    await waitForRetries();

    expect(screen.getByRole("heading", { name: "Could not load the albums" })).toBeInTheDocument();
    expect(screen.queryByText("Homogenic")).not.toBeInTheDocument();
  });

  it("keeps the albums when the same list is requested again and fails", async () => {
    const answers = { "/api/albums": albums([KIND_OF_BLUE]) };
    const fetchMock = stubApi(answers);
    renderApp("/");
    await screen.findByText("Kind of Blue");

    answers["/api/albums"] = serverError;
    await comeBackToTab();
    await waitForRetries();

    expect(listRequests(fetchMock)).toHaveLength(5);
    expect(screen.getByText("Kind of Blue")).toBeInTheDocument();
    expect(grid()).toHaveAttribute("aria-busy", "false");
    expect(screen.queryByText("Could not load the albums")).not.toBeInTheDocument();
  });
});
