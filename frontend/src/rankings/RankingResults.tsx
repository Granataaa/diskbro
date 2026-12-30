import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { type RankingFilters, rankingsQueryOptions } from "../api/rankings";
import { AlbumCover } from "../components/AlbumCover";
import { PageButtons } from "../components/PageButtons";
import { TryAgainButton } from "../components/TryAgainButton";
import { isFiltering } from "./filters";

const LINK = "text-indigo-700 hover:underline";

type RankingResultsProps = {
  filters: RankingFilters;
  /** Address of the first page with the same filters. */
  firstPagePath: string;
  onPageChange: (page: number) => void;
};

/** The ranked albums that match the filters, or the reason why there are none. */
export function RankingResults({ filters, firstPagePath, onPageChange }: RankingResultsProps) {
  const { data, isPending, isPlaceholderData, refetch } = useQuery(rankingsQueryOptions(filters));

  // The data comes before the status: when the same request is repeated and fails, the rankings
  // loaded before are still in `data` and stay on the page.
  if (data && data.items.length > 0) {
    const pageCount = Math.ceil(data.total / data.page_size);
    return (
      <>
        <ol
          aria-busy={isPlaceholderData}
          className={`divide-y divide-gray-200 ${isPlaceholderData ? "opacity-60" : ""}`}
        >
          {data.items.map((item) => (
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
                    ★ {item.album.average_rating} ({item.rating_count}{" "}
                    {item.rating_count === 1 ? "rating" : "ratings"})
                  </p>
                </div>
              </Link>
            </li>
          ))}
        </ol>
        {pageCount > 1 && (
          <PageButtons
            page={data.page}
            pageCount={pageCount}
            isLoading={isPlaceholderData}
            onChange={onPageChange}
          />
        )}
        <p className="mt-8 text-sm">
          <a href="https://www.discogs.com" className={LINK}>
            Data provided by Discogs.
          </a>
        </p>
      </>
    );
  }
  // An empty answer to the filters before says nothing about these ones.
  if (isPending || isPlaceholderData) {
    return <p>Loading…</p>;
  }
  if (data?.total === 0) {
    return <p>{isFiltering(filters) ? "No albums found" : "No rated albums yet"}</p>;
  }
  if (data) {
    return (
      <>
        <p>No albums on this page</p>
        <p className="mt-4">
          <Link to={firstPagePath} className={LINK}>
            Go to the first page
          </Link>
        </p>
      </>
    );
  }
  return (
    <>
      <h2 className="text-lg font-bold">Could not load the rankings</h2>
      <TryAgainButton onClick={() => void refetch()} />
    </>
  );
}
