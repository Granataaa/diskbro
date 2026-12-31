import { describe, expect, it } from "vitest";

import {
  availableDecades,
  formatDecade,
  isFiltering,
  parseDecade,
  type PeriodMode,
  readFilters,
  readPeriodMode,
} from "./filters";

const NO_FILTERS = { genre: "", year_from: null, year_to: null, page: 1 };

describe("readFilters", () => {
  it("reads every value of the address", () => {
    const params = new URLSearchParams("genre=Jazz&year_from=1959&year_to=1969&page=2");

    const filters = readFilters(params);

    expect(filters).toEqual({ genre: "Jazz", year_from: 1959, year_to: 1969, page: 2 });
  });

  it.each([
    "",
    "period=year",
    "period=decade",
    "period=range",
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

describe("readPeriodMode", () => {
  it.each<[string, PeriodMode]>([
    ["", "all"],
    ["genre=Jazz", "all"],
    ["year_from=1997&year_to=1997", "year"],
    ["year_from=0&year_to=0", "year"],
    ["year_from=-5&year_to=-5", "year"],
    ["year_from=1990&year_to=1999", "decade"],
    ["year_from=0&year_to=9", "decade"],
    ["year_from=1959&year_to=1997", "range"],
    ["year_from=1959", "range"],
    ["year_to=1997", "range"],
    ["year_from=1997&year_to=1959", "range"],
    ["year_from=-10&year_to=-1", "range"],
    ["year_from=1991&year_to=2000", "range"],
  ])("infers %s as %s when period is absent", (address, expected) => {
    const params = new URLSearchParams(address);

    const mode = readPeriodMode(params, readFilters(params));

    expect(mode).toBe(expected);
  });

  it.each<[string, PeriodMode]>([
    ["period=year", "year"],
    ["period=year&year_from=1997&year_to=1997", "year"],
    ["period=decade", "decade"],
    ["period=decade&year_from=1990&year_to=1999", "decade"],
    ["period=range", "range"],
    ["period=range&year_from=1990&year_to=1999", "range"],
    ["period=range&year_from=1997&year_to=1997", "range"],
    ["period=range&year_from=1959", "range"],
  ])("keeps an explicit valid period in ?%s as %s", (address, expected) => {
    const params = new URLSearchParams(address);

    const mode = readPeriodMode(params, readFilters(params));

    expect(mode).toBe(expected);
  });

  it.each<[string, PeriodMode]>([
    ["period=year&year_from=1990&year_to=1999", "decade"],
    ["period=year&year_from=1959&year_to=1997", "range"],
    ["period=year&year_from=1959", "range"],
    ["period=decade&year_from=1997&year_to=1997", "year"],
    ["period=decade&year_from=1959&year_to=1997", "range"],
    ["period=decade&year_to=1999", "range"],
    ["period=all&year_from=1997&year_to=1997", "year"],
    ["period=unknown", "all"],
    ["period=unknown&year_from=1990&year_to=1999", "decade"],
  ])("falls back when period in ?%s is inconsistent or unrecognized", (address, expected) => {
    const params = new URLSearchParams(address);

    const mode = readPeriodMode(params, readFilters(params));

    expect(mode).toBe(expected);
  });
});

describe("availableDecades", () => {
  it("deduplicates, drops negative years, and sorts newest first", () => {
    const years = [1959, 1997, -5, 2024, 1990, 2015, 2020, 0, 9];

    const decades = availableDecades(years);

    expect(decades).toEqual(["2020s", "2010s", "1990s", "1950s", "0s"]);
  });

  it("returns an empty list for no years", () => {
    expect(availableDecades([])).toEqual([]);
  });
});

describe("formatDecade", () => {
  it.each([
    [1990, 1999, "1990s"],
    [0, 9, "0s"],
  ])("formats %i..%i as %s", (from, to, expected) => {
    expect(formatDecade(from, to)).toBe(expected);
  });

  it.each([
    [null, null],
    [1990, null],
    [null, 1999],
    [1990, 1998],
    [1991, 2000],
    [-10, -1],
  ])("returns empty string for non-decade %s..%s", (from, to) => {
    expect(formatDecade(from, to)).toBe("");
  });
});

describe("parseDecade", () => {
  it.each([
    ["1990s", { year_from: 1990, year_to: 1999 }],
    ["0s", { year_from: 0, year_to: 9 }],
  ])("parses %s into its inclusive year bounds", (label, expected) => {
    expect(parseDecade(label)).toEqual(expected);
  });

  it.each(["", "1990", "1995s", "-10s", "abc", "9999999999999999999990s"])(
    "returns null for invalid decade %s",
    (label) => {
      expect(parseDecade(label)).toBeNull();
    },
  );
});
