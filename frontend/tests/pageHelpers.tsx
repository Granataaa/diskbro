import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter, useLocation, useNavigate } from "react-router";
import { vi } from "vitest";

import type { AlbumDetail, AlbumSummary } from "../src/api/albums";
import { App } from "../src/App";

export const KIND_OF_BLUE: AlbumSummary = {
  id: 1,
  title: "Kind of Blue",
  artist: "Miles Davis",
  year: 1959,
  genres: ["Jazz"],
  cover_url: "https://example.com/kind-of-blue.jpg",
  average_rating: 4.3,
};

export const KIND_OF_BLUE_DETAIL: AlbumDetail = {
  ...KIND_OF_BLUE,
  label: "Columbia",
  tracklist: [],
  discogs_id: 1365432,
  rating_count: 12,
};

// Each call makes a new response, because a body can be read only once.
export type Answer = () => Promise<Response>;

export function json(body: unknown): Answer {
  return () => Promise.resolve(Response.json(body));
}

/** One page of a list. `total` is the number of items in all the pages. */
export function pageOf<Item>(items: Item[], { total = items.length, page = 1 } = {}): Answer {
  return json({ items, total, page, page_size: 20 });
}

export function after(ms: number, answer: Answer): Answer {
  return async () => {
    await new Promise((resolve) => setTimeout(resolve, ms));
    return answer();
  };
}

export const serverError: Answer = () =>
  Promise.resolve(new Response("Internal Server Error", { status: 500 }));

export const noAnswer: Answer = () => Promise.reject(new TypeError("Failed to fetch"));

/**
 * Makes the `stubApi` of a test file. `defaults` has the answers, by path, to the requests that a
 * test says nothing about.
 *
 * In `answers` the key is a path, or a path with its parameters, which comes first. A test can
 * change `answers` between two requests.
 */
export function createStubApi(defaults: Record<string, Answer>) {
  return (answers: Record<string, Answer> = {}) => {
    const fetchMock = vi.fn((url: string) => {
      const path = url.split("?")[0];
      return (answers[url] ?? answers[path] ?? defaults[path] ?? noAnswer)();
    });
    vi.stubGlobal("fetch", fetchMock);
    return fetchMock;
  };
}

export type FetchMock = ReturnType<ReturnType<typeof createStubApi>>;

/** The addresses with parameters that the page requested from `path`, in order. */
export function requestsTo(path: string, fetchMock: FetchMock): string[] {
  return fetchMock.mock.calls.map(([url]) => url).filter((url) => url.startsWith(`${path}?`));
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
export function renderApp(...paths: string[]) {
  render(
    <MemoryRouter initialEntries={paths}>
      <App />
      <BrowserBar />
    </MemoryRouter>,
  );
  return userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
}

type User = ReturnType<typeof renderApp>;

export function goBack(user: User) {
  return user.click(screen.getByRole("button", { name: "Back" }));
}

export function address() {
  return screen.getByRole("status", { name: "Address" }).textContent;
}

/** The app at `path`, with links to go from one album straight to another. */
export function renderAppWithAlbumLinks(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Link to="/albums/1">Open album 1</Link>
      <Link to="/albums/2">Open album 2</Link>
      <App />
    </MemoryRouter>,
  );
  return userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
}

export function menu(name: string) {
  return screen.getByRole("combobox", { name });
}

export function optionsOf(name: string) {
  return within(menu(name))
    .getAllByRole("option")
    .map((option) => option.textContent);
}

export function button(name: string) {
  return screen.getByRole("button", { name });
}

export function queryButton(name: string) {
  return screen.queryByRole("button", { name });
}

export function list() {
  return within(screen.getByRole("main")).getByRole("list");
}

export async function advance(ms: number) {
  await act(() => vi.advanceTimersByTimeAsync(ms));
}

/** A failed request is retried after 1, 2 and 4 seconds. */
export async function waitForRetries() {
  await advance(8000);
}

/** TanStack Query requests the data again when the user comes back to the browser tab. */
export async function comeBackToTab() {
  await act(async () => {
    window.dispatchEvent(new Event("visibilitychange"));
    await vi.advanceTimersByTimeAsync(0);
  });
}
