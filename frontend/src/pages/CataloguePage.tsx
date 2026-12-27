import { useQuery } from "@tanstack/react-query";
import { useRef } from "react";
import { useSearchParams } from "react-router";

import { genresQueryOptions, labelsQueryOptions, yearsQueryOptions } from "../api/filters";
import { AlbumResults } from "../catalogue/AlbumResults";
import { isFiltering, readFilters } from "../catalogue/filters";
import { useSearchText } from "../catalogue/useSearchText";
import { SelectField } from "../components/SelectField";
import { TextField } from "../components/TextField";

/** The search, the filters and the page number are in the page address. */
export function CataloguePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [searchText, setSearchText] = useSearchText();
  const listTop = useRef<HTMLDivElement>(null);
  // While the values load, or when they cannot be loaded, the menus still work without them.
  const { data: genres = [] } = useQuery(genresQueryOptions());
  const { data: years = [] } = useQuery(yearsQueryOptions());
  const { data: labels = [] } = useQuery(labelsQueryOptions());
  const filters = readFilters(searchParams);

  function changeFilter(name: "genre" | "year" | "label", value: string) {
    const next = new URLSearchParams(searchParams);
    setOrDelete(next, name, value);
    // The text in the box may not be in the address yet.
    setOrDelete(next, "q", searchText);
    next.delete("page");
    setSearchParams(next);
  }

  function changePage(page: number) {
    const next = new URLSearchParams(searchParams);
    if (searchText === (searchParams.get("q") ?? "")) {
      setOrDelete(next, "page", page === 1 ? "" : String(page));
    } else {
      // The text in the box is not in the address yet: it is a new search, from its first page.
      setOrDelete(next, "q", searchText);
      next.delete("page");
    }
    setSearchParams(next);
    listTop.current?.scrollIntoView();
  }

  return (
    <>
      <h1 className="text-2xl font-bold">Catalogue</h1>
      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <TextField
          label="Search"
          type="search"
          placeholder="Title or artist"
          value={searchText}
          onChange={(event) => setSearchText(event.target.value)}
        />
        <SelectField
          label="Genre"
          value={filters.genre}
          values={genres}
          onChange={(value) => changeFilter("genre", value)}
        />
        <SelectField
          label="Year"
          value={filters.year === null ? "" : String(filters.year)}
          values={years.map(String)}
          onChange={(value) => changeFilter("year", value)}
        />
        <SelectField
          label="Label"
          value={filters.label}
          values={labels}
          onChange={(value) => changeFilter("label", value)}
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
        <AlbumResults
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
  return query === "" ? "/" : `/?${query}`;
}
