import { queryOptions } from "@tanstack/react-query";

import { ApiError, apiRequest } from "./client";

export type Track = {
  position: string;
  title: string;
  duration: string | null;
};

export type AlbumDetail = {
  id: number;
  title: string;
  artist: string;
  year: number | null;
  genres: string[];
  label: string | null;
  cover_url: string | null;
  tracklist: Track[];
  discogs_id: number | null;
  average_rating: number | null;
  rating_count: number;
};

/**
 * `id` is the text from the page address. The data is `null` when the album does not exist: as an
 * error, "not found" would leave the album loaded before in the cache.
 */
export function albumQueryOptions(id: string) {
  return queryOptions({ queryKey: ["albums", id], queryFn: () => fetchAlbum(id) });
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
