import { queryOptions } from "@tanstack/react-query";

import { ApiError, apiRequest } from "./client";

/** The score the logged-in user gave to the album. The data is `null` when there is none yet. */
export function myScoreQueryOptions(albumId: number) {
  return queryOptions({
    queryKey: ["users", "me", "ratings", albumId],
    queryFn: () => fetchMyScore(albumId),
  });
}

/** Save a new score, or replace the one the user gave before. */
export async function saveMyScore(albumId: number, score: number): Promise<void> {
  await apiRequest(ratingPath(albumId), { method: "PUT", body: { score } });
}

/** A rating already removed, for example in another tab, counts as removed. */
export async function removeMyScore(albumId: number): Promise<void> {
  try {
    await apiRequest<void>(ratingPath(albumId), { method: "DELETE" });
  } catch (error) {
    if (!isNotFound(error)) throw error;
  }
}

async function fetchMyScore(albumId: number): Promise<number | null> {
  try {
    const { score } = await apiRequest<{ score: number }>(ratingPath(albumId));
    return score;
  } catch (error) {
    if (isNotFound(error)) return null;
    throw error;
  }
}

function ratingPath(albumId: number): string {
  return `/albums/${albumId}/rating`;
}

function isNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}
