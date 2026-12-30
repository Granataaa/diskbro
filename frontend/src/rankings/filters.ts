import type { RankingFilters } from "../api/rankings";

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

function readInteger(text: string | null, pattern: RegExp): number | null {
  if (text === null || !pattern.test(text)) return null;
  // A longer number would be sent as "1e+21", which the API refuses.
  return Math.min(Math.max(Number(text), Number.MIN_SAFE_INTEGER), Number.MAX_SAFE_INTEGER);
}
