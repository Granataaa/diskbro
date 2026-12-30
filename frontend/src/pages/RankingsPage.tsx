import { useQuery } from "@tanstack/react-query";
import { useRef } from "react";
import { useSearchParams } from "react-router";

import { genresQueryOptions, yearsQueryOptions } from "../api/filters";
import { SelectField } from "../components/SelectField";
import { isFiltering, readFilters } from "../rankings/filters";
import { RankingResults } from "../rankings/RankingResults";

/** The filters and the page number are in the page address. */
export function RankingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const listTop = useRef<HTMLDivElement>(null);
  // While the values load, or when they cannot be loaded, the menus still work without them.
  const { data: genres = [] } = useQuery(genresQueryOptions());
  const { data: years = [] } = useQuery(yearsQueryOptions());
  const filters = readFilters(searchParams);

  function changeFilter(name: "genre" | "year_from" | "year_to", value: string) {
    const next = new URLSearchParams(searchParams);
    setOrDelete(next, name, value);
    next.delete("page");
    setSearchParams(next);
  }

  function changePage(page: number) {
    const next = new URLSearchParams(searchParams);
    setOrDelete(next, "page", page === 1 ? "" : String(page));
    setSearchParams(next);
    listTop.current?.scrollIntoView();
  }

  return (
    <>
      <h1 className="text-2xl font-bold">Rankings</h1>
      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        <SelectField
          label="Genre"
          value={filters.genre}
          values={genres}
          onChange={(value) => changeFilter("genre", value)}
        />
        <SelectField
          label="From year"
          value={filters.year_from === null ? "" : String(filters.year_from)}
          values={years.map(String)}
          onChange={(value) => changeFilter("year_from", value)}
        />
        <SelectField
          label="To year"
          value={filters.year_to === null ? "" : String(filters.year_to)}
          values={years.map(String)}
          onChange={(value) => changeFilter("year_to", value)}
        />
      </div>
      {isFiltering(filters) && (
        <button
          type="button"
          onClick={() => setSearchParams({})}
          className="mt-4 text-indigo-700 hover:underline"
        >
          Clear filters
        </button>
      )}
      <div ref={listTop} className="mt-8">
        <RankingResults
          filters={filters}
          firstPagePath={firstPagePath(searchParams)}
          onPageChange={changePage}
        />
      </div>
    </>
  );
}

function setOrDelete(params: URLSearchParams, name: string, value: string): void {
  if (value === "") params.delete(name);
  else params.set(name, value);
}

function firstPagePath(searchParams: URLSearchParams): string {
  const params = new URLSearchParams(searchParams);
  params.delete("page");
  const query = params.toString();
  return query === "" ? "/rankings" : `/rankings?${query}`;
}
