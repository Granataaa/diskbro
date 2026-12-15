import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";

import { App } from "./App";

function renderApp(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

function headerLinks() {
  return within(screen.getByRole("banner")).getAllByRole("link");
}

describe("pages", () => {
  it.each([
    ["/", "Catalogue"],
    ["/rankings", "Rankings"],
    ["/does-not-exist", "Page not found"],
  ])("shows %s with the heading %s inside the layout", (path, heading) => {
    renderApp(path);

    expect(
      within(screen.getByRole("main")).getByRole("heading", { level: 1, name: heading }),
    ).toBeInTheDocument();
    expect(
      within(screen.getByRole("banner")).getByRole("navigation"),
    ).toBeInTheDocument();
  });
});

describe("header", () => {
  it("has exactly three links, with the right addresses", () => {
    renderApp("/");

    expect(headerLinks().map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
      ["diskbro", "/"],
      ["Catalogue", "/"],
      ["Rankings", "/rankings"],
    ]);
  });

  it.each([
    ["diskbro", "/rankings", "Catalogue"],
    ["Catalogue", "/rankings", "Catalogue"],
    ["Rankings", "/", "Rankings"],
  ])("opens the right page when %s is clicked on %s", async (link, startPath, heading) => {
    const user = userEvent.setup();
    renderApp(startPath);

    await user.click(screen.getByRole("link", { name: link }));

    expect(screen.getByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
  });

  it.each([
    ["only Catalogue", "/", ["Catalogue"]],
    ["only Rankings", "/rankings", ["Rankings"]],
    ["no link", "/does-not-exist", []],
  ])("marks %s as current on %s", (_name, path, expected) => {
    renderApp(path);

    const current = headerLinks().filter((link) => link.getAttribute("aria-current") === "page");
    expect(current.map((link) => link.textContent)).toEqual(expected);
  });
});
