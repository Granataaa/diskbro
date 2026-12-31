import type { AlbumFilters } from "../api/albums";
import { readInteger } from "../utils/searchParams";

/** Read the search, the filters and the page from the page address. A wrong number is ignored. */
export function readFilters(searchParams: URLSearchParams): AlbumFilters {
  const page = readInteger(searchParams.get("page"), /^\d+$/);
  return {
    // backend/schemas/album.py removes the same spaces: change them together.
    q: (searchParams.get("q") ?? "").trim(),
    genre: searchParams.get("genre") ?? "",
    year: readInteger(searchParams.get("year"), /^-?\d+$/),
    label: searchParams.get("label") ?? "",
    page: page === null || page < 1 ? 1 : page,
  };
}

/** The page alone is not a filter. */
export function isFiltering({ q, genre, year, label }: AlbumFilters): boolean {
  return q !== "" || genre !== "" || year !== null || label !== "";
}
