import { describe, expect, it } from "vitest";

import { pathOf, readLoginState } from "./loginState";

describe("readLoginState", () => {
  it.each([[null], [undefined], ["/rankings"], [42], [{}]])(
    "returns the catalogue without a notice for %j",
    (state) => {
      expect(readLoginState(state)).toEqual({ from: "/" });
    },
  );

  it("ignores values of the wrong type", () => {
    expect(readLoginState({ from: 42, notice: true })).toEqual({ from: "/" });
  });

  it.each(["/", "/profile", "/a?b=1#c"])("keeps the page %j", (from) => {
    expect(readLoginState({ from })).toEqual({ from });
  });

  it.each([
    "https://evil.example",
    "//evil.example",
    "/\\evil.example",
    "/\t/evil.example",
    "javascript:alert(1)",
    "rankings",
    "",
  ])("replaces %j, which is not a page of this site, with the catalogue", (from) => {
    expect(readLoginState({ from })).toEqual({ from: "/" });
  });

  it.each(["expired", "created"])("keeps the notice %j", (notice) => {
    expect(readLoginState({ from: "/profile", notice })).toEqual({ from: "/profile", notice });
  });

  it("ignores an unknown notice and keeps the page", () => {
    expect(readLoginState({ from: "/profile", notice: "hello" })).toEqual({ from: "/profile" });
  });
});

describe("pathOf", () => {
  it("joins the parts of an address", () => {
    expect(pathOf({ pathname: "/a", search: "?b=1", hash: "#c" })).toBe("/a?b=1#c");
  });
});
