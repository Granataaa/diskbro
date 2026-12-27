import { queryOptions } from "@tanstack/react-query";

import { apiRequest } from "./client";

export function genresQueryOptions() {
  return queryOptions({ queryKey: ["genres"], queryFn: () => apiRequest<string[]>("/genres") });
}

export function labelsQueryOptions() {
  return queryOptions({ queryKey: ["labels"], queryFn: () => apiRequest<string[]>("/labels") });
}

export function yearsQueryOptions() {
  return queryOptions({ queryKey: ["years"], queryFn: () => apiRequest<number[]>("/years") });
}
