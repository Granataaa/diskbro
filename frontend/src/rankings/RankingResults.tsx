import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { type RankingFilters, rankingsQueryOptions } from "../api/rankings";
import { AlbumCover } from "../components/AlbumCover";
import { PagedAlbums } from "../components/PagedAlbums";
import { ratingText } from "../utils/ratingText";
import { isFiltering } from "./filters";

type RankingResultsProps = {
  filters: RankingFilters;
  /** Address of the first page with the same filters. */
  firstPagePath: string;
  onPageChange: (page: number) => void;
};

/** The ranked albums that match the filters, or the reason why there are none. */
export function RankingResults({ filters, firstPagePath, onPageChange }: RankingResultsProps) {
  const query = useQuery(rankingsQueryOptions(filters));

  return (
    <PagedAlbums
      query={query}
      isFiltering={isFiltering(filters)}
      emptyText="No rated albums yet"
      errorHeading="Could not load the rankings"
      firstPagePath={firstPagePath}
      onPageChange={onPageChange}
    >
      {(items) => (
        <ol
          aria-busy={query.isPlaceholderData}
          className={`divide-y divide-gray-200 ${query.isPlaceholderData ? "opacity-60" : ""}`}
        >
          {items.map((item) => (
            <li key={item.album.id}>
              <Link
                to={`/albums/${item.album.id}`}
                className="group flex items-center gap-4 py-4 sm:gap-6"
              >
                <span className="w-10 shrink-0 text-xl font-bold text-gray-600 sm:w-12 sm:text-2xl">
                  #{item.position}
                </span>
                <div className="w-32 shrink-0 sm:w-40">
                  <AlbumCover
                    key={item.album.cover_url}
                    url={item.album.cover_url}
                    title={item.album.title}
                  />
                </div>
                <div className="min-w-0 flex-1 wrap-anywhere">
                  <p className="font-bold group-hover:underline">{item.album.title}</p>
                  <p className="text-gray-700">{item.album.artist}</p>
                  {item.album.year !== null && (
                    <p className="text-sm text-gray-600">{item.album.year}</p>
                  )}
                  {item.album.genres.length > 0 && (
                    <div className="mt-1 flex flex-wrap gap-2">
                      {item.album.genres.map((genre, index) => (
                        <span key={index} className="rounded-full bg-gray-200 px-3 py-0.5 text-sm">
                          {genre}
                        </span>
                      ))}
                    </div>
                  )}
                  <p className="mt-1 text-sm">
                    ★ {ratingText(item.album.average_rating, item.rating_count)}
                  </p>
                </div>
              </Link>
            </li>
          ))}
        </ol>
      )}
    </PagedAlbums>
  );
}
