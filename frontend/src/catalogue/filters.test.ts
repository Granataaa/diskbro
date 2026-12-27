import { describe, expect, it } from "vitest";

import { isFiltering, readFilters } from "./filters";

const NO_FILTERS = { q: "", genre: "", year: null, label: "", page: 1 };

describe("readFilters", () => {
  it("reads every value of the address", () => {
    const params = new URLSearchParams("q=miles&genre=Jazz&year=1959&label=Columbia&page=2");

    const filters = readFilters(params);

    expect(filters).toEqual({ q: "miles", genre: "Jazz", year: 1959, label: "Columbia", page: 2 });
  });

  it("removes the spaces around the search", () => {
    const filters = readFilters(new URLSearchParams({ q: "  miles davis " }));

    expect(filters.q).toBe("miles davis");
  });

  it.each(["", "page=abc", "page=0", "page=-1", "page=1.5", "year=abc", "year=1959.0", "year="])(
    "has the first page and no filters for the address ?%s",
    (address) => {
      const filters = readFilters(new URLSearchParams(address));

      expect(filters).toEqual(NO_FILTERS);
    },
  );

  it.each([
    ["year=-1", { year: -1 }],
    ["year=0", { year: 0 }],
    ["year=99999999999999999999999", { year: 9007199254740991 }],
    ["year=-99999999999999999999999", { year: -9007199254740991 }],
    ["page=99999999999999999999999", { page: 9007199254740991 }],
  ])("reads the number in ?%s as one that the API accepts", (address, expected) => {
    const filters = readFilters(new URLSearchParams(address));

    expect(filters).toEqual({ ...NO_FILTERS, ...expected });
  });
});

describe("isFiltering", () => {
  it.each([{ q: "miles" }, { genre: "Jazz" }, { year: 0 }, { label: "Columbia" }])(
    "is true with %o",
    (filter) => {
      expect(isFiltering({ ...NO_FILTERS, ...filter })).toBe(true);
    },
  );

  it("is false with only a page", () => {
    expect(isFiltering({ ...NO_FILTERS, page: 2 })).toBe(false);
  });
});
