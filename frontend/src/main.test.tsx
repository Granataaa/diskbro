import { act, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import type { AlbumDetail } from "./api/albums";

const KIND_OF_BLUE: AlbumDetail = {
  id: 1,
  title: "Kind of Blue",
  artist: "Miles Davis",
  year: 1959,
  genres: ["Jazz"],
  label: "Columbia",
  cover_url: null,
  tracklist: [],
  discogs_id: 1365432,
  average_rating: null,
  rating_count: 0,
};

async function startApp(path: string) {
  window.history.replaceState(null, "", path);
  document.body.innerHTML = '<div id="root"></div>';
  // main.tsx runs when it is imported, and a module already imported does not run again.
  vi.resetModules();
  await act(() => import("./main"));
}

afterEach(() => {
  vi.useRealTimers();
  window.history.replaceState(null, "", "/");
});

it("renders the app into the root element", async () => {
  vi.stubGlobal("fetch", (url: string) =>
    Promise.resolve(Response.json(url.startsWith("/api/albums?") ? { items: [], total: 0 } : [])),
  );

  await startApp("/");

  expect(await screen.findByRole("heading", { level: 1, name: "Catalogue" })).toBeInTheDocument();
});

it("loads a page opened offline by itself when the network comes back", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));
  await startApp("/albums/1");
  // A failed request is retried after 1, 2 and 4 seconds.
  await act(() => vi.advanceTimersByTimeAsync(8000));
  expect(screen.getByRole("heading", { name: "Could not load the album" })).toBeInTheDocument();

  // Only the album: the app of the test before is still running, and it requests its lists again.
  vi.stubGlobal("fetch", (url: string) =>
    url === "/api/albums/1"
      ? Promise.resolve(Response.json(KIND_OF_BLUE))
      : Promise.reject(new TypeError("Failed to fetch")),
  );
  act(() => {
    window.dispatchEvent(new Event("online"));
  });

  expect(await screen.findByRole("heading", { name: "Kind of Blue" })).toBeInTheDocument();
});
