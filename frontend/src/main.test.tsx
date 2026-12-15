import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

it("renders the app into the root element", async () => {
  document.body.innerHTML = '<div id="root"></div>';

  await import("./main");

  expect(await screen.findByRole("heading", { level: 1, name: "Catalogue" })).toBeInTheDocument();
});
