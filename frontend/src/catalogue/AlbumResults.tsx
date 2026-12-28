import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { type AlbumFilters, albumListQueryOptions } from "../api/albums";
import { AlbumCard } from "../components/AlbumCard";
import { PageButtons } from "../components/PageButtons";
import { TryAgainButton } from "../components/TryAgainButton";
import { isFiltering } from "./filters";

const LINK = "text-indigo-700 hover:underline";

type AlbumResultsProps = {
  filters: AlbumFilters;
  /** Address of the first page with the same search and filters. */
  firstPagePath: string;
  onPageChange: (page: number) => void;
};

/** The albums that match the filters, or the reason why there are none. */
export function AlbumResults({ filters, firstPagePath, onPageChange }: AlbumResultsProps) {
  const { data, isPending, isPlaceholderData, refetch } = useQuery(albumListQueryOptions(filters));

  // The data comes before the status: when the same request is repeated and fails, the albums
  // loaded before are still in `data` and stay on the page.
  if (data && data.items.length > 0) {
    const pageCount = Math.ceil(data.total / data.page_size);
    return (
      <>
        <ul
          aria-busy={isPlaceholderData}
          className={`grid grid-cols-2 gap-6 sm:grid-cols-3 lg:grid-cols-4 ${isPlaceholderData ? "opacity-60" : ""}`}
        >
          {data.items.map((album) => (
            <li key={album.id}>
              <AlbumCard album={album} />
            </li>
          ))}
        </ul>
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
  // An empty answer to the search before says nothing about this one.
  if (isPending || isPlaceholderData) {
    return <p>Loading…</p>;
  }
  if (data?.total === 0) {
    return <p>{isFiltering(filters) ? "No albums found" : "The catalogue is empty"}</p>;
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
      <h2 className="text-lg font-bold">Could not load the albums</h2>
      <TryAgainButton onClick={() => void refetch()} />
    </>
  );
}
