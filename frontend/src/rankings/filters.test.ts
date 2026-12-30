import { describe, expect, it } from "vitest";

import { isFiltering, readFilters } from "./filters";

const NO_FILTERS = { genre: "", year_from: null, year_to: null, page: 1 };

describe("readFilters", () => {
  it("reads every value of the address", () => {
    const params = new URLSearchParams("genre=Jazz&year_from=1959&year_to=1969&page=2");

    const filters = readFilters(params);

    expect(filters).toEqual({ genre: "Jazz", year_from: 1959, year_to: 1969, page: 2 });
  });

  it.each([
    "",
    "page=abc",
    "page=0",
    "page=-1",
    "page=1.5",
    "year_from=abc",
    "year_from=1959.0",
    "year_from=",
    "year_to=abc",
    "year_to=1969.0",
    "year_to=",
  ])("has the first page and no filters for the address ?%s", (address) => {
    const filters = readFilters(new URLSearchParams(address));

    expect(filters).toEqual(NO_FILTERS);
  });

  it.each([
    ["year_from=-1", { year_from: -1 }],
    ["year_from=0", { year_from: 0 }],
    ["year_to=-1", { year_to: -1 }],
    ["year_to=0", { year_to: 0 }],
    ["year_from=99999999999999999999999", { year_from: 9007199254740991 }],
    ["year_from=-99999999999999999999999", { year_from: -9007199254740991 }],
    ["year_to=99999999999999999999999", { year_to: 9007199254740991 }],
    ["year_to=-99999999999999999999999", { year_to: -9007199254740991 }],
    ["page=99999999999999999999999", { page: 9007199254740991 }],
  ])("reads the number in ?%s as one that the API accepts", (address, expected) => {
    const filters = readFilters(new URLSearchParams(address));

    expect(filters).toEqual({ ...NO_FILTERS, ...expected });
  });
});

describe("isFiltering", () => {
  it.each([{ genre: "Jazz" }, { year_from: 0 }, { year_to: 0 }])("is true with %o", (filter) => {
    expect(isFiltering({ ...NO_FILTERS, ...filter })).toBe(true);
  });

  it("is false with only a page", () => {
    expect(isFiltering({ ...NO_FILTERS, page: 2 })).toBe(false);
  });
});
