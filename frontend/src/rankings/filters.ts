import type { RankingFilters } from "../api/rankings";

export type PeriodMode = "all" | "year" | "decade" | "range";

/** Read the filters and the page from the page address. A wrong number is ignored. */
export function readFilters(searchParams: URLSearchParams): RankingFilters {
  const page = readInteger(searchParams.get("page"), /^\d+$/);
  return {
    genre: searchParams.get("genre") ?? "",
    year_from: readInteger(searchParams.get("year_from"), /^-?\d+$/),
    year_to: readInteger(searchParams.get("year_to"), /^-?\d+$/),
    page: page === null || page < 1 ? 1 : page,
  };
}

/** The page alone is not a filter. */
export function isFiltering({ genre, year_from, year_to }: RankingFilters): boolean {
  return genre !== "" || year_from !== null || year_to !== null;
}

/**
 * Determine the active period mode from the URL. Keeps an explicit valid `period` param stable
 * and falls back to inferring the mode from `year_from` and `year_to` otherwise.
 */
export function readPeriodMode(
  searchParams: URLSearchParams,
  { year_from, year_to }: RankingFilters,
): PeriodMode {
  const period = searchParams.get("period");
  if (period === "range") return "range";
  if (period === "year") {
    if ((year_from === null && year_to === null) || (year_from !== null && year_from === year_to)) {
      return "year";
    }
    return inferPeriodMode(year_from, year_to);
  }
  if (period === "decade") {
    if ((year_from === null && year_to === null) || isDecadeRange(year_from, year_to)) {
      return "decade";
    }
    return inferPeriodMode(year_from, year_to);
  }
  return inferPeriodMode(year_from, year_to);
}

/** Unique non-negative decades derived from the given years, newest first. */
export function availableDecades(years: number[]): string[] {
  const decades = new Set<number>();
  for (const year of years) {
    if (year >= 0) decades.add(Math.floor(year / 10) * 10);
  }
  return [...decades].sort((a, b) => b - a).map((decade) => `${decade}s`);
}

export function formatDecade(yearFrom: number | null, yearTo: number | null): string {
  return yearFrom !== null && isDecadeRange(yearFrom, yearTo) ? `${yearFrom}s` : "";
}

export function parseDecade(label: string): { year_from: number; year_to: number } | null {
  const match = /^(\d+)s$/.exec(label);
  if (match === null) return null;
  const start = Number(match[1]);
  if (start % 10 !== 0 || !Number.isSafeInteger(start + 9)) return null;
  return { year_from: start, year_to: start + 9 };
}

function isDecadeRange(from: number | null, to: number | null): boolean {
  return from !== null && to !== null && from >= 0 && from % 10 === 0 && to === from + 9;
}

function inferPeriodMode(from: number | null, to: number | null): PeriodMode {
  if (from === null && to === null) return "all";
  if (from !== null && from === to) return "year";
  if (isDecadeRange(from, to)) return "decade";
  return "range";
}

function readInteger(text: string | null, pattern: RegExp): number | null {
  if (text === null || !pattern.test(text)) return null;
  // A longer number would be sent as "1e+21", which the API refuses.
  return Math.min(Math.max(Number(text), Number.MIN_SAFE_INTEGER), Number.MAX_SAFE_INTEGER);
}
