export function readInteger(text: string | null, pattern: RegExp): number | null {
  if (text === null || !pattern.test(text)) return null;
  // A longer number would be sent as "1e+21", which the API refuses.
  return Math.min(Math.max(Number(text), Number.MIN_SAFE_INTEGER), Number.MAX_SAFE_INTEGER);
}

export function setOrDelete(params: URLSearchParams, name: string, value: string): void {
  if (value === "") params.delete(name);
  else params.set(name, value);
}

/** The address of the page at `path` with the same parameters, without the page number. */
export function firstPagePath(path: string, searchParams: URLSearchParams): string {
  const params = new URLSearchParams(searchParams);
  params.delete("page");
  const query = params.toString();
  return query === "" ? path : `${path}?${query}`;
}
