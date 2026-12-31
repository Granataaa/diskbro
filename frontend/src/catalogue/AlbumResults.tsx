import { useQuery } from "@tanstack/react-query";

import { type AlbumFilters, albumListQueryOptions } from "../api/albums";
import { AlbumCard } from "../components/AlbumCard";
import { PagedAlbums } from "../components/PagedAlbums";
import { isFiltering } from "./filters";

type AlbumResultsProps = {
  filters: AlbumFilters;
  /** Address of the first page with the same search and filters. */
  firstPagePath: string;
  onPageChange: (page: number) => void;
};

/** The albums that match the filters, or the reason why there are none. */
export function AlbumResults({ filters, firstPagePath, onPageChange }: AlbumResultsProps) {
  const query = useQuery(albumListQueryOptions(filters));

  return (
    <PagedAlbums
      query={query}
      isFiltering={isFiltering(filters)}
      emptyText="The catalogue is empty"
      errorHeading="Could not load the albums"
      firstPagePath={firstPagePath}
      onPageChange={onPageChange}
    >
      {(items) => (
        <ul
          aria-busy={query.isPlaceholderData}
          className={`grid grid-cols-2 gap-6 sm:grid-cols-3 lg:grid-cols-4 ${query.isPlaceholderData ? "opacity-60" : ""}`}
        >
          {items.map((album) => (
            <li key={album.id}>
              <AlbumCard album={album} />
            </li>
          ))}
        </ul>
      )}
    </PagedAlbums>
  );
}
