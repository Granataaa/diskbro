import { onlineManager, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "./client";
import { createQueryClient, shouldRetryQuery } from "./queryClient";

function QueryResult({ queryFn }: { queryFn: () => Promise<string> }) {
  const { data, error } = useQuery({ queryKey: ["test"], queryFn });
  return <p>{error ? "Query failed" : data}</p>;
}

function renderQuery(queryFn: () => Promise<string>) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <QueryResult queryFn={queryFn} />
    </QueryClientProvider>,
  );
}

describe("createQueryClient", () => {
  // The online state is shared by every test of the file.
  afterEach(() => {
    onlineManager.setOnline(true);
  });

  it("lets a component show the data of a query", async () => {
    renderQuery(() => Promise.resolve("Kind of Blue"));

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
  });

  it("calls a query that fails with a 404 exactly once", async () => {
    const queryFn = vi.fn(() => Promise.reject(new ApiError(404, "Album not found")));

    renderQuery(queryFn);

    expect(await screen.findByText("Query failed")).toBeInTheDocument();
    expect(queryFn).toHaveBeenCalledOnce();
  });

  it("runs a query when the browser is offline", async () => {
    onlineManager.setOnline(false);

    renderQuery(() => Promise.resolve("Kind of Blue"));

    expect(await screen.findByText("Kind of Blue")).toBeInTheDocument();
  });
});

describe("shouldRetryQuery", () => {
  it("retries a 500 until it has failed three times", () => {
    const error = new ApiError(500, undefined);

    expect(shouldRetryQuery(0, error)).toBe(true);
    expect(shouldRetryQuery(2, error)).toBe(true);
    expect(shouldRetryQuery(3, error)).toBe(false);
  });
});
