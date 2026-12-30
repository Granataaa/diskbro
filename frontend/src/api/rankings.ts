import { keepPreviousData, queryOptions } from "@tanstack/react-query";

import type { AlbumSummary } from "./albums";
import { apiRequest } from "./client";

export type RankingItem = {
  position: number;
  album: AlbumSummary;
  ranking_score: number;
  rating_count: number;
};

/** One page of the rankings; `total` counts the ranked albums of every page. */
export type RankingList = {
  items: RankingItem[];
  total: number;
  page: number;
  page_size: number;
};

/** An empty text or `null` means "any". */
export type RankingFilters = {
  genre: string;
  year_from: number | null;
  year_to: number | null;
  page: number;
};

/** While another filter or page loads, the data is still the one before it. */
export function rankingsQueryOptions(filters: RankingFilters) {
  return queryOptions({
    queryKey: ["rankings", filters],
    queryFn: () => apiRequest<RankingList>("/rankings", { query: filters }),
    placeholderData: keepPreviousData,
  });
}
