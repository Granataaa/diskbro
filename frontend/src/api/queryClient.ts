import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "./client";

// The default number of retries in TanStack Query.
const MAX_RETRIES = 3;

/** Retry failed queries, except on a 4xx: the same request would fail again. */
export function shouldRetryQuery(failureCount: number, error: Error): boolean {
  if (error instanceof ApiError && error.status >= 400 && error.status < 500) {
    return false;
  }
  return failureCount < MAX_RETRIES;
}

/** A function rather than a shared instance, so that each test gets an empty cache. */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: shouldRetryQuery,
        // By default no request is sent while the browser is offline: a page would stay on
        // "Loading…" with no error.
        networkMode: "always",
        // networkMode "always" turns this off: a page would keep its error after a reconnect.
        refetchOnReconnect: true,
      },
    },
  });
}
