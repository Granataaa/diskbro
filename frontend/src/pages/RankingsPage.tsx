import { useQuery } from "@tanstack/react-query";
import { useId, useRef } from "react";
import { useSearchParams } from "react-router";

import { genresQueryOptions, yearsQueryOptions } from "../api/filters";
import { SelectField } from "../components/SelectField";
import {
  availableDecades,
  formatDecade,
  isFiltering,
  parseDecade,
  type PeriodMode,
  readFilters,
  readPeriodMode,
} from "../rankings/filters";
import { RankingResults } from "../rankings/RankingResults";

const PERIOD_OPTIONS: { value: PeriodMode; label: string }[] = [
  { value: "all", label: "All time" },
  { value: "year", label: "Year" },
  { value: "decade", label: "Decade" },
  { value: "range", label: "Year range" },
];

/** The filters and the page number are in the page address. */
export function RankingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const listTop = useRef<HTMLDivElement>(null);
  // While the values load, or when they cannot be loaded, the menus still work without them.
  const { data: genres = [] } = useQuery(genresQueryOptions());
  const { data: years = [] } = useQuery(yearsQueryOptions());
  const filters = readFilters(searchParams);
  const periodMode = readPeriodMode(searchParams, filters);
  const yearOptions = years.map(String);

  function changeGenre(value: string) {
    const next = new URLSearchParams(searchParams);
    setOrDelete(next, "genre", value);
    next.delete("page");
    setSearchParams(next);
  }

  function changePeriodMode(nextMode: PeriodMode) {
    const next = new URLSearchParams(searchParams);
    setOrDelete(next, "period", nextMode === "all" ? "" : nextMode);
    next.delete("year_from");
    next.delete("year_to");
    if (filters.year_from !== null || filters.year_to !== null) {
      next.delete("page");
    }
    setSearchParams(next);
  }

  function changeYear(value: string) {
    const next = new URLSearchParams(searchParams);
    next.set("period", "year");
    setOrDelete(next, "year_from", value);
    setOrDelete(next, "year_to", value);
    next.delete("page");
    setSearchParams(next);
  }

  function changeDecade(value: string) {
    const next = new URLSearchParams(searchParams);
    next.set("period", "decade");
    const range = parseDecade(value);
    setOrDelete(next, "year_from", range === null ? "" : String(range.year_from));
    setOrDelete(next, "year_to", range === null ? "" : String(range.year_to));
    next.delete("page");
    setSearchParams(next);
  }

  function changeYearBound(name: "year_from" | "year_to", value: string) {
    const next = new URLSearchParams(searchParams);
    next.set("period", "range");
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
      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <SelectField label="Genre" value={filters.genre} values={genres} onChange={changeGenre} />
        <PeriodField value={periodMode} onChange={changePeriodMode} />
        {periodMode === "year" && (
          <SelectField
            label="Year"
            value={filters.year_from === null ? "" : String(filters.year_from)}
            values={yearOptions}
            onChange={changeYear}
          />
        )}
        {periodMode === "decade" && (
          <SelectField
            label="Decade"
            value={formatDecade(filters.year_from, filters.year_to)}
            values={availableDecades(years)}
            onChange={changeDecade}
          />
        )}
        {periodMode === "range" && (
          <>
            <SelectField
              label="From year"
              value={filters.year_from === null ? "" : String(filters.year_from)}
              values={yearOptions}
              onChange={(value) => changeYearBound("year_from", value)}
            />
            <SelectField
              label="To year"
              value={filters.year_to === null ? "" : String(filters.year_to)}
              values={yearOptions}
              onChange={(value) => changeYearBound("year_to", value)}
            />
          </>
        )}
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

type PeriodFieldProps = {
  value: PeriodMode;
  onChange: (value: PeriodMode) => void;
};

function PeriodField({ value, onChange }: PeriodFieldProps) {
  const id = useId();

  return (
    <div>
      <label htmlFor={id} className="font-bold">
        Period
      </label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value as PeriodMode)}
        className="mt-1 block w-full rounded border border-gray-400 bg-white px-3 py-2"
      >
        {PERIOD_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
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
