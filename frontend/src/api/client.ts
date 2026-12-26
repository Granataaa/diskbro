import { expireSession, getToken } from "../auth/session";

export type ApiRequestOptions = {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  query?: Record<string, string | number | boolean | null | undefined>;
  body?: unknown;
};

/** The server answered with a status outside 200-299. */
export class ApiError extends Error {
  readonly status: number;
  /** A string for most errors, a list for a 422, `undefined` when the body has none. */
  readonly detail: unknown;

  constructor(status: number, detail: unknown) {
    super(`API request failed with status ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

/** The request got no answer, for example because the server is unreachable. */
export class NetworkError extends Error {
  constructor(cause: unknown) {
    super("The server could not be reached", { cause });
    this.name = "NetworkError";
  }
}

/**
 * Send a request to `/api` + `path`, with the token of the session if there is one. A 401 to that
 * token ends the session. For endpoints that answer 204, use `apiRequest<void>`.
 */
export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const { method = "GET", query = {}, body } = options;
  const headers: Record<string, string> = { Accept: "application/json" };
  const init: RequestInit = { method, headers };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const token = getToken();
  if (token !== null) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await send(buildUrl(path, query), init);
  if (response.status === 401 && token !== null) {
    expireSession(token);
  }
  if (!response.ok) {
    throw new ApiError(response.status, await readDetail(response));
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

function buildUrl(path: string, query: NonNullable<ApiRequestOptions["query"]>): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") {
      params.set(name, String(value));
    }
  }
  const queryString = params.toString();
  return queryString ? `/api${path}?${queryString}` : `/api${path}`;
}

async function send(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch (error) {
    throw new NetworkError(error);
  }
}

async function readDetail(response: Response): Promise<unknown> {
  try {
    const body: unknown = await response.json();
    return typeof body === "object" && body !== null && "detail" in body ? body.detail : undefined;
  } catch {
    // Not JSON: a plain-text 500, or the empty 502 of the Vite proxy.
    return undefined;
  }
}
