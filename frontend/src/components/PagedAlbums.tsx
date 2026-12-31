import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link } from "react-router";

import { PageButtons } from "./PageButtons";
import { TryAgainButton } from "./TryAgainButton";

const LINK = "text-indigo-700 hover:underline";

type PagedAlbumsProps<Item> = {
  query: UseQueryResult<{ items: Item[]; total: number; page: number; page_size: number }>;
  isFiltering: boolean;
  /** Shown when there are no albums and no filter is active. */
  emptyText: string;
  errorHeading: string;
  /** Address of the first page with the same filters. */
  firstPagePath: string;
  onPageChange: (page: number) => void;
  /** Gives the list. Called only when there are items. */
  children: (items: Item[]) => ReactNode;
};

/** One page of a list of albums with its page buttons, or the reason why there is no list. */
export function PagedAlbums<Item>({
  query,
  isFiltering,
  emptyText,
  errorHeading,
  firstPagePath,
  onPageChange,
  children,
}: PagedAlbumsProps<Item>) {
  const { data, isPending, isPlaceholderData, refetch } = query;

  // The data comes before the status: when the same request is repeated and fails, the albums
  // loaded before are still in `data` and stay on the page.
  if (data && data.items.length > 0) {
    const pageCount = Math.ceil(data.total / data.page_size);
    return (
      <>
        {children(data.items)}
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
    return <p>{isFiltering ? "No albums found" : emptyText}</p>;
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
      <h2 className="text-lg font-bold">{errorHeading}</h2>
      <TryAgainButton onClick={() => void refetch()} />
    </>
  );
}
