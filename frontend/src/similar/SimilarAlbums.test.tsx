import { screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import {
  advance,
  after,
  type Answer,
  comeBackToTab,
  createStubApi,
  json,
  KIND_OF_BLUE_DETAIL,
  renderAppWithAlbumLinks,
  waitForRetries,
} from "../../tests/pageHelpers";
import type { AlbumSummary } from "../api/albums";

const SIMILAR_URL = "/api/albums/1/similar?limit=5";

const SOMETHIN_ELSE: AlbumSummary = {
  id: 7,
  title: "Somethin' Else",
  artist: "Cannonball Adderley",
  year: 1958,
  genres: ["Jazz"],
  cover_url: null,
  average_rating: 4.1,
};

// A lower id and a later title than the album before it: the page must keep the order it gets.
const TIME_OUT: AlbumSummary = { ...SOMETHIN_ELSE, id: 3, title: "Time Out" };

// Not the real detail text: the page must decide on the status code.
const notAvailable: Answer = () =>
  Promise.resolve(Response.json({ detail: "Not now" }, { status: 503 }));

const stubApi = createStubApi({ "/api/albums/1": json(KIND_OF_BLUE_DETAIL) });

/** Opens the album page and returns its "Similar albums" section. */
async function renderSection(answers: Record<string, Answer>) {
  const fetchMock = stubApi(answers);
  const user = renderAppWithAlbumLinks("/albums/1");
  const heading = await screen.findByRole("heading", { level: 2, name: "Similar albums" });
  const element = heading.closest("section")!;
  return { fetchMock, user, element, section: within(element) };
}

beforeEach(() => {
  // Without shouldAdvanceTime, the findBy… queries never end.
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  vi.useRealTimers();
});

it("shows the albums in the order of the answer, each with a link to its page", async () => {
  const { section } = await renderSection({ [SIMILAR_URL]: json([SOMETHIN_ELSE, TIME_OUT]) });

  await section.findByText("Somethin' Else");

  const cards = section.getAllByRole("listitem").map((item) => within(item).getByRole("link"));
  expect(cards.map((card) => card.getAttribute("href"))).toEqual(["/albums/7", "/albums/3"]);
  expect(cards[0]).toHaveTextContent("Somethin' Else");
  expect(cards[1]).toHaveTextContent("Time Out");
});

it("comes after the tracklist and outside the two columns", async () => {
  const { element } = await renderSection({ [SIMILAR_URL]: json([SOMETHIN_ELSE]) });

  const tracklist = screen.getByRole("heading", { level: 2, name: "Tracklist" });
  expect(tracklist.compareDocumentPosition(element)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  // The columns are inside one child of the page, and the section is its next child.
  expect(element.parentElement).toBe(screen.getByRole("main"));
  expect(element.previousElementSibling).toContainElement(tracklist);
  expect(element.previousElementSibling).toContainElement(
    screen.getByRole("heading", { level: 1, name: "Kind of Blue" }),
  );
});

it("shows the album while the similar albums are loading", async () => {
  const { section } = await renderSection({ [SIMILAR_URL]: after(5000, json([SOMETHIN_ELSE])) });

  expect(screen.getByRole("heading", { level: 1, name: "Kind of Blue" })).toBeInTheDocument();
  expect(section.getByText("Loading…")).toBeInTheDocument();
  expect(section.queryByRole("link")).not.toBeInTheDocument();

  await advance(5000);

  expect(section.getByText("Somethin' Else")).toBeInTheDocument();
  expect(section.queryByText("Loading…")).not.toBeInTheDocument();
});

it("says that there are no similar albums, without a credit to Discogs", async () => {
  const { section } = await renderSection({ [SIMILAR_URL]: json([]) });

  expect(await section.findByText("No similar albums found")).toBeInTheDocument();
  expect(section.queryByText("Loading…")).not.toBeInTheDocument();
  expect(section.queryByRole("link")).not.toBeInTheDocument();
});

it.each([
  ["from Discogs", 1365432],
  ["not from Discogs", null],
])("credits Discogs below the cards on the page of an album %s", async (_name, discogsId) => {
  const { section } = await renderSection({
    "/api/albums/1": json({ ...KIND_OF_BLUE_DETAIL, discogs_id: discogsId }),
    [SIMILAR_URL]: json([SOMETHIN_ELSE]),
  });

  const credit = await section.findByRole("link", { name: "Data provided by Discogs." });

  expect(credit).toHaveAttribute("href", "https://www.discogs.com");
  expect(section.getByRole("list").compareDocumentPosition(credit)).toBe(
    Node.DOCUMENT_POSITION_FOLLOWING,
  );
});

it("offers to try again after a 503 and its retries", async () => {
  const answers = { [SIMILAR_URL]: notAvailable };
  const { fetchMock, user, section } = await renderSection(answers);
  await waitForRetries();
  expect(screen.getByRole("heading", { level: 1, name: "Kind of Blue" })).toBeInTheDocument();
  expect(section.getByText("Could not load the similar albums")).toBeInTheDocument();
  expect(section.queryByText("Loading…")).not.toBeInTheDocument();
  expect(section.queryByRole("link")).not.toBeInTheDocument();
  fetchMock.mockClear();

  answers[SIMILAR_URL] = json([SOMETHIN_ELSE]);
  await user.click(section.getByRole("button", { name: "Try again" }));

  expect(await section.findByText("Somethin' Else")).toBeInTheDocument();
  expect(section.queryByText("Could not load the similar albums")).not.toBeInTheDocument();
  expect(section.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([SIMILAR_URL]);
});

it("keeps the albums when a later request fails, also after its retries", async () => {
  const answers = { [SIMILAR_URL]: json([SOMETHIN_ELSE]) };
  const { fetchMock, section } = await renderSection(answers);
  await section.findByText("Somethin' Else");
  const countRequests = () => fetchMock.mock.calls.filter(([url]) => url === SIMILAR_URL).length;

  answers[SIMILAR_URL] = notAvailable;
  await comeBackToTab();

  expect(countRequests()).toBe(2);
  expect(section.getByText("Somethin' Else")).toBeInTheDocument();

  await waitForRetries();

  expect(countRequests()).toBe(5);
  expect(section.getByText("Somethin' Else")).toBeInTheDocument();
  expect(section.queryByText("Could not load the similar albums")).not.toBeInTheDocument();
});
