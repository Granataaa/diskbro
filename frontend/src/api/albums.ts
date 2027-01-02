import { keepPreviousData, queryOptions } from "@tanstack/react-query";

import { ApiError, apiRequest } from "./client";

export type Track = {
  position: string;
  title: string;
  duration: string | null;
};

export type AlbumSummary = {
  id: number;
  title: string;
  artist: string;
  year: number | null;
  genres: string[];
  cover_url: string | null;
  average_rating: number | null;
};

export type AlbumDetail = AlbumSummary & {
  label: string | null;
  tracklist: Track[];
  discogs_id: number | null;
  rating_count: number;
};

/** One page of the album list; `total` counts the albums of every page. */
export type AlbumList = {
  items: AlbumSummary[];
  total: number;
  page: number;
  page_size: number;
};

/** An empty text or `null` means "any". */
export type AlbumFilters = {
  q: string;
  genre: string;
  year: number | null;
  label: string;
  page: number;
};

/** While another search, filter or page loads, the data is still the one before it. */
export function albumListQueryOptions(filters: AlbumFilters) {
  return queryOptions({
    queryKey: ["albums", "list", filters],
    queryFn: () => apiRequest<AlbumList>("/albums", { query: filters }),
    placeholderData: keepPreviousData,
  });
}

/**
 * `id` is the text from the page address. The data is `null` when the album does not exist: as an
 * error, "not found" would leave the album loaded before in the cache.
 */
export function albumQueryOptions(id: string) {
  return queryOptions({ queryKey: ["albums", id], queryFn: () => fetchAlbum(id) });
}

export function similarAlbumsQueryOptions(id: number) {
  return queryOptions({
    queryKey: ["albums", "similar", id],
    queryFn: () => apiRequest<AlbumSummary[]>(`/albums/${id}/similar`, { query: { limit: 5 } }),
  });
}

async function fetchAlbum(id: string): Promise<AlbumDetail | null> {
  try {
    // Encoded, because an id typed by hand can have characters such as "/" or "?" in it.
    return await apiRequest<AlbumDetail>(`/albums/${encodeURIComponent(id)}`);
  } catch (error) {
    // 422: the id is not an integer.
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) return null;
    throw error;
  }
}
