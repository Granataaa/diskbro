import { describe, expect, it, vi } from "vitest";

import { getToken, hasExpired, startSession } from "../auth/session";
import { ApiError, apiRequest, type ApiRequestOptions, NetworkError } from "./client";

function stubFetch(response: Response) {
  const fetchMock = vi
    .fn<(url: string, init?: RequestInit) => Promise<Response>>()
    .mockResolvedValue(response);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function sentRequest(fetchMock: ReturnType<typeof stubFetch>) {
  expect(fetchMock).toHaveBeenCalledOnce();
  const [url, init] = fetchMock.mock.calls[0];
  return { url: new URL(url, "http://localhost"), init, headers: new Headers(init?.headers) };
}

async function requestError(path: string): Promise<unknown> {
  return apiRequest(path).then(
    () => expect.fail("the request should have failed"),
    (error: unknown) => error,
  );
}

describe("requests", () => {
  it.each<NonNullable<ApiRequestOptions["method"]>>(["GET", "POST", "PUT", "DELETE"])(
    "sends %s with its method",
    async (method) => {
      const fetchMock = stubFetch(Response.json({}));

      await apiRequest("/albums", { method });

      expect(sentRequest(fetchMock).init?.method).toBe(method);
    },
  );

  it("sends a GET without body to /api + path by default", async () => {
    const fetchMock = stubFetch(Response.json([]));

    await apiRequest("/albums");

    const { url, init, headers } = sentRequest(fetchMock);
    expect(url.pathname).toBe("/api/albums");
    expect(url.search).toBe("");
    expect(init?.method).toBe("GET");
    expect(init?.body).toBeUndefined();
    expect(headers.get("Accept")).toBe("application/json");
    expect(headers.has("Content-Type")).toBe(false);
  });

  it("keeps snake_case names unchanged in the body and in the response", async () => {
    const fetchMock = stubFetch(Response.json({ id: 1, rating_count: 2 }, { status: 201 }));

    const result = await apiRequest("/albums", {
      method: "POST",
      body: { cover_url: "https://example.com/cover.jpg" },
    });

    const { init, headers } = sentRequest(fetchMock);
    expect(init?.body).toBe('{"cover_url":"https://example.com/cover.jpg"}');
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(result).toEqual({ id: 1, rating_count: 2 });
  });

  it("encodes special characters in query parameters", async () => {
    const fetchMock = stubFetch(Response.json([]));

    await apiRequest("/albums", { query: { genre: "Brass & Military" } });

    const { url } = sentRequest(fetchMock);
    expect([...url.searchParams]).toEqual([["genre", "Brass & Military"]]);
  });

  it("leaves out unset and empty query parameters but sends 0 and false", async () => {
    const fetchMock = stubFetch(Response.json([]));

    await apiRequest("/albums", {
      query: { label: undefined, genre: null, q: "", year: 0, rated: false },
    });

    const { url } = sentRequest(fetchMock);
    expect([...url.searchParams]).toEqual([
      ["year", "0"],
      ["rated", "false"],
    ]);
  });
});

describe("responses", () => {
  it("returns undefined for a 204", async () => {
    stubFetch(new Response(null, { status: 204 }));

    await expect(apiRequest<void>("/albums/1", { method: "DELETE" })).resolves.toBeUndefined();
  });

  it("throws the status and detail of a 404", async () => {
    stubFetch(Response.json({ detail: "Album not found" }, { status: 404 }));

    const error = await requestError("/albums/1");

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 404, detail: "Album not found" });
  });

  it("throws the detail list of a 422", async () => {
    const detail = [
      { type: "int_parsing", loc: ["path", "id"], msg: "Not an integer", input: "x" },
    ];
    stubFetch(Response.json({ detail }, { status: 422 }));

    const error = await requestError("/albums/x");

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 422, detail });
  });

  it.each([
    ["a plain-text 500", new Response("Internal Server Error", { status: 500 }), 500],
    ["an empty 502", new Response(null, { status: 502 }), 502],
    ["a JSON body without detail", Response.json(null, { status: 503 }), 503],
  ])("throws the status without detail for %s", async (_name, response, status) => {
    stubFetch(response);

    const error = await requestError("/albums");

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status, detail: undefined });
  });

  it("throws a NetworkError, not an ApiError, when the server is unreachable", async () => {
    const cause = new TypeError("Failed to fetch");
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockRejectedValue(cause));

    const error = await requestError("/albums");

    expect(error).toBeInstanceOf(NetworkError);
    expect(error).not.toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ cause });
  });
});

describe("session", () => {
  function unauthorized() {
    return Response.json({ detail: "Not authenticated" }, { status: 401 });
  }

  it("sends the token when there is one", async () => {
    startSession("alice-token");
    const fetchMock = stubFetch(Response.json({}));

    await apiRequest("/users/me");

    expect(sentRequest(fetchMock).headers.get("Authorization")).toBe("Bearer alice-token");
  });

  it("sends no Authorization header without a token", async () => {
    const fetchMock = stubFetch(Response.json({}));

    await apiRequest("/albums");

    expect(sentRequest(fetchMock).headers.has("Authorization")).toBe(false);
  });

  it("expires after a 401 to a request with the token", async () => {
    startSession("alice-token");
    stubFetch(unauthorized());

    const error = await requestError("/users/me");

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 401, detail: "Not authenticated" });
    expect(getToken()).toBeNull();
    expect(hasExpired()).toBe(true);
  });

  it("does not expire after a 401 to a request without a token", async () => {
    stubFetch(unauthorized());

    const error = await requestError("/auth/login");

    expect(error).toMatchObject({ status: 401 });
    expect(hasExpired()).toBe(false);
  });

  it("is not ended by a late 401 to the token of an older session", async () => {
    startSession("alice-token");
    vi.stubGlobal("fetch", () => {
      // Bob logs in while Alice's request waits for its answer.
      startSession("bob-token");
      return Promise.resolve(unauthorized());
    });

    const error = await requestError("/users/me");

    expect(error).toMatchObject({ status: 401 });
    expect(getToken()).toBe("bob-token");
    expect(hasExpired()).toBe(false);
  });

  it("stays after a 500", async () => {
    startSession("alice-token");
    stubFetch(new Response("Internal Server Error", { status: 500 }));

    await requestError("/users/me");

    expect(getToken()).toBe("alice-token");
    expect(hasExpired()).toBe(false);
  });

  it("stays when the server is unreachable", async () => {
    startSession("alice-token");
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockRejectedValue(new TypeError()));

    const error = await requestError("/users/me");

    expect(error).toBeInstanceOf(NetworkError);
    expect(getToken()).toBe("alice-token");
    expect(hasExpired()).toBe(false);
  });
});
