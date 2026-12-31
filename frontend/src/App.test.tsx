import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { BrowserRouter, MemoryRouter, useNavigate } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import { getToken, startSession } from "./auth/session";

const EXPIRED = "Your session has expired, please log in again";

type Answer = (init: RequestInit) => Promise<Response>;

function failWith(status: number): Answer {
  // Not the real detail text: the pages must decide on the status code.
  return () => Promise.resolve(Response.json({ detail: "No" }, { status }));
}

const noAnswer: Answer = () => Promise.reject(new TypeError("Failed to fetch"));

const neverAnswers: Answer = () => new Promise(() => {});

function authorizationOf(init: RequestInit) {
  return new Headers(init.headers).get("Authorization");
}

/** The user "alice" has the token "alice-token", and so on for any other username. */
const currentUser: Answer = (init) => {
  const username = /^Bearer (\w+)-token$/.exec(authorizationOf(init) ?? "")?.[1];
  return username ? Promise.resolve(Response.json({ id: 1, username })) : failWith(401)(init);
};

const logIn: Answer = (init) => {
  const { username } = JSON.parse(init.body as string) as { username: string };
  return Promise.resolve(
    Response.json({ access_token: `${username}-token`, token_type: "bearer" }),
  );
};

const register: Answer = () =>
  Promise.resolve(Response.json({ id: 1, username: "alice" }, { status: 201 }));

const noAlbums: Answer = () =>
  Promise.resolve(Response.json({ items: [], total: 0, page: 1, page_size: 20 }));

const emptyList: Answer = () => Promise.resolve(Response.json([]));

/** A working server with no albums, except for the paths in `answers`. */
function stubApi(answers: Record<string, Answer> = {}) {
  const allAnswers: Record<string, Answer> = {
    "/api/users/me": currentUser,
    "/api/auth/login": logIn,
    "/api/auth/register": register,
    "/api/albums": noAlbums,
    "/api/rankings": noAlbums,
    "/api/genres": emptyList,
    "/api/labels": emptyList,
    "/api/years": emptyList,
    ...answers,
  };
  const fetchMock = vi.fn((url: string, init: RequestInit) =>
    (allAnswers[url.split("?")[0]] ?? noAnswer)(init),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderApp(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

/** Stands for the "Back" button of the browser. */
function BackButton() {
  const navigate = useNavigate();
  return (
    <button type="button" onClick={() => void navigate(-1)}>
      Back
    </button>
  );
}

/** The user opened `paths` one after the other, and is now on the last one. */
function renderAppWithBackButton(paths: string[]) {
  render(
    <MemoryRouter initialEntries={paths}>
      <App />
      <BackButton />
    </MemoryRouter>,
  );
}

function header() {
  return within(screen.getByRole("banner"));
}

function headerLinks() {
  return header().getAllByRole("link");
}

function headerLinkNames() {
  return headerLinks().map((link) => link.textContent);
}

function findPage(heading: string) {
  return screen.findByRole("heading", { level: 1, name: heading });
}

type User = ReturnType<typeof userEvent.setup>;

async function sendLoginForm(user: User, username = "alice") {
  const page = within(screen.getByRole("main"));
  await user.type(page.getByLabelText("Username"), username);
  await user.type(page.getByLabelText("Password"), "Bluetrain!");
  await user.click(page.getByRole("button", { name: "Log in" }));
}

async function sendRegistrationForm(user: User) {
  const page = within(screen.getByRole("main"));
  await user.type(page.getByLabelText("Username"), "alice");
  await user.type(page.getByLabelText("Password"), "Bluetrain!");
  await user.type(page.getByLabelText("Confirm password"), "Bluetrain!");
  await user.click(page.getByRole("button", { name: "Register" }));
}

/** What the browser does in this tab when another tab logs in or out. */
function changeTokenInAnotherTab(token: string | null) {
  if (token === null) {
    localStorage.removeItem("diskbro.token");
  } else {
    localStorage.setItem("diskbro.token", token);
  }
  act(() => {
    window.dispatchEvent(new StorageEvent("storage", { key: "diskbro.token", newValue: token }));
  });
}

beforeEach(() => {
  stubApi();
});

describe("pages", () => {
  it.each([
    ["/", "Catalogue"],
    ["/rankings", "Rankings"],
    ["/login", "Log in"],
    ["/register", "Register"],
    ["/does-not-exist", "Page not found"],
  ])("shows %s with the heading %s inside the layout", (path, heading) => {
    renderApp(path);

    expect(
      within(screen.getByRole("main")).getByRole("heading", { level: 1, name: heading }),
    ).toBeInTheDocument();
    expect(header().getByRole("navigation")).toBeInTheDocument();
  });

  it("keeps a logged-in user on /profile, also after a reload", async () => {
    stubApi();
    startSession("alice-token");

    const { unmount } = renderApp("/profile");
    expect(await findPage("Profile")).toBeInTheDocument();
    unmount();
    renderApp("/profile");

    expect(await findPage("Profile")).toBeInTheDocument();
  });

  it.each(["/login", "/register"])(
    "opens the catalogue for a logged-in user on %s",
    async (path) => {
      stubApi();
      startSession("alice-token");

      renderApp(path);

      expect(await findPage("Catalogue")).toBeInTheDocument();
    },
  );
});

describe("header", () => {
  it("has exactly five links when logged out, with the right addresses", () => {
    renderApp("/");

    expect(headerLinks().map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
      ["diskbro", "/"],
      ["Catalogue", "/"],
      ["Rankings", "/rankings"],
      ["Log in", "/login"],
      ["Register", "/register"],
    ]);
    expect(header().queryByRole("button")).not.toBeInTheDocument();
  });

  it("has the username and a logout button when logged in", async () => {
    stubApi();
    startSession("alice-token");
    renderApp("/");

    expect(await header().findByRole("link", { name: "alice" })).toBeInTheDocument();
    expect(headerLinks().map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
      ["diskbro", "/"],
      ["Catalogue", "/"],
      ["Rankings", "/rankings"],
      ["alice", "/profile"],
    ]);
    expect(header().getByRole("button", { name: "Log out" })).toBeInTheDocument();
  });

  it("says Profile while the username is not available", () => {
    stubApi({ "/api/users/me": neverAnswers });
    startSession("alice-token");
    renderApp("/");

    expect(header().getByRole("link", { name: "Profile" })).toHaveAttribute("href", "/profile");
  });

  it.each([
    ["diskbro", "/rankings", "Catalogue"],
    ["Catalogue", "/rankings", "Catalogue"],
    ["Rankings", "/", "Rankings"],
    ["Log in", "/", "Log in"],
    ["Register", "/", "Register"],
  ])("opens the right page when %s is clicked on %s", async (link, startPath, heading) => {
    const user = userEvent.setup();
    renderApp(startPath);

    await user.click(screen.getByRole("link", { name: link }));

    expect(screen.getByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
  });

  it.each([
    ["only Catalogue", "/", ["Catalogue"]],
    ["only Rankings", "/rankings", ["Rankings"]],
    ["only Log in", "/login", ["Log in"]],
    ["only Register", "/register", ["Register"]],
    ["no link", "/does-not-exist", []],
  ])("marks %s as current on %s", (_name, path, expected) => {
    renderApp(path);

    const current = headerLinks().filter((link) => link.getAttribute("aria-current") === "page");
    expect(current.map((link) => link.textContent)).toEqual(expected);
  });

  it("marks the username as current on /profile", async () => {
    stubApi();
    startSession("alice-token");
    renderApp("/profile");

    expect(await header().findByRole("link", { name: "alice" })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });
});

describe("login", () => {
  it("lasts after a reload, and requests carry the token", async () => {
    const fetchMock = stubApi();
    const { unmount } = renderApp("/login");
    await sendLoginForm(userEvent.setup());
    expect(await header().findByRole("link", { name: "alice" })).toBeInTheDocument();
    unmount();
    fetchMock.mockClear();

    renderApp("/");

    expect(await header().findByRole("link", { name: "alice" })).toBeInTheDocument();
    const userRequests = fetchMock.mock.calls.filter(([url]) => url === "/api/users/me");
    expect(userRequests.map(([, init]) => authorizationOf(init))).toEqual(["Bearer alice-token"]);
  });

  it("goes back to the page where the user clicked Log in", async () => {
    stubApi();
    const user = userEvent.setup();
    renderApp("/rankings");

    await user.click(header().getByRole("link", { name: "Log in" }));
    await sendLoginForm(user);

    expect(await findPage("Rankings")).toBeInTheDocument();
  });

  it("ends on the catalogue when /login was opened directly", async () => {
    stubApi();
    renderApp("/login");

    await sendLoginForm(userEvent.setup());

    expect(await findPage("Catalogue")).toBeInTheDocument();
  });

  it("is asked before /profile, which opens afterwards", async () => {
    stubApi();
    renderApp("/profile");
    expect(await findPage("Log in")).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();

    await sendLoginForm(userEvent.setup());

    expect(await findPage("Profile")).toBeInTheDocument();
  });
});

describe("registration", () => {
  it("logs the user in and goes back to the page before the login page", async () => {
    stubApi();
    const user = userEvent.setup();
    renderApp("/rankings");

    await user.click(header().getByRole("link", { name: "Log in" }));
    await user.click(within(screen.getByRole("main")).getByRole("link", { name: "Register" }));
    await sendRegistrationForm(user);

    expect(await findPage("Rankings")).toBeInTheDocument();
    expect(await header().findByRole("link", { name: "alice" })).toBeInTheDocument();
  });

  it("opens the login page when only the automatic login fails", async () => {
    stubApi({ "/api/auth/login": failWith(500) });
    renderApp("/register");

    await sendRegistrationForm(userEvent.setup());

    expect(await findPage("Log in")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Account created, please log in");
    expect(headerLinkNames()).toContain("Log in");
  });
});

it("asks for a login on /profile when the browser blocks the storage", async () => {
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
    throw new DOMException("Access is denied for this document", "SecurityError");
  });

  renderApp("/profile");

  expect(await findPage("Log in")).toBeInTheDocument();
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
});

describe("the Back button", () => {
  it("after a login skips the login page that opened instead of /profile", async () => {
    stubApi();
    const user = userEvent.setup();
    renderAppWithBackButton(["/", "/profile"]);
    await sendLoginForm(user);
    expect(await findPage("Profile")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Back" }));

    expect(await findPage("Catalogue")).toBeInTheDocument();
  });

  it("after a registration skips the login and registration pages", async () => {
    stubApi();
    const user = userEvent.setup();
    renderAppWithBackButton(["/", "/rankings"]);
    await user.click(header().getByRole("link", { name: "Log in" }));
    await user.click(header().getByRole("link", { name: "Register" }));
    await sendRegistrationForm(user);
    expect(await findPage("Rankings")).toBeInTheDocument();

    // The visit of /rankings before the login.
    await user.click(screen.getByRole("button", { name: "Back" }));
    expect(await findPage("Rankings")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Back" }));

    expect(await findPage("Catalogue")).toBeInTheDocument();
  });

  it("skips the registration page when only the automatic login failed", async () => {
    stubApi({ "/api/auth/login": failWith(500) });
    const user = userEvent.setup();
    renderAppWithBackButton(["/", "/register"]);
    await sendRegistrationForm(user);
    expect(await findPage("Log in")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Back" }));

    expect(await findPage("Catalogue")).toBeInTheDocument();
  });

  it("skips /profile after a logout in another tab", async () => {
    stubApi();
    startSession("alice-token");
    renderAppWithBackButton(["/rankings", "/profile"]);
    expect(await findPage("Profile")).toBeInTheDocument();
    changeTokenInAnotherTab(null);
    expect(await findPage("Catalogue")).toBeInTheDocument();

    await userEvent.setup().click(screen.getByRole("button", { name: "Back" }));

    expect(await findPage("Rankings")).toBeInTheDocument();
  });
});

describe("logout", () => {
  afterEach(() => {
    window.history.replaceState(null, "", "/");
  });

  // The real app uses a BrowserRouter.
  it.each([
    ["MemoryRouter", () => renderApp("/profile")],
    [
      "BrowserRouter",
      () => {
        window.history.replaceState(null, "", "/profile");
        render(
          <BrowserRouter>
            <App />
          </BrowserRouter>,
        );
      },
    ],
  ])("on /profile opens the catalogue in a %s", async (_name, renderProfile) => {
    stubApi();
    startSession("alice-token");
    renderProfile();
    expect(await findPage("Profile")).toBeInTheDocument();

    await userEvent.setup().click(screen.getByRole("button", { name: "Log out" }));

    expect(await findPage("Catalogue")).toBeInTheDocument();
    expect(headerLinkNames()).toEqual(["diskbro", "Catalogue", "Rankings", "Log in", "Register"]);
    expect(localStorage.getItem("diskbro.token")).toBeNull();
  });

  it("on a public page opens the catalogue too", async () => {
    stubApi();
    startSession("alice-token");
    renderApp("/rankings");

    await userEvent.setup().click(screen.getByRole("button", { name: "Log out" }));

    expect(await findPage("Catalogue")).toBeInTheDocument();
  });

  it("sends no request for the user's data", async () => {
    const fetchMock = stubApi();
    startSession("alice-token");
    renderApp("/");
    expect(await header().findByRole("link", { name: "alice" })).toBeInTheDocument();
    fetchMock.mockClear();

    await userEvent.setup().click(screen.getByRole("button", { name: "Log out" }));

    expect(headerLinkNames()).toContain("Log in");
    expect(fetchMock.mock.calls.map(([url]) => url)).not.toContain("/api/users/me");
    expect(fetchMock.mock.calls.filter(([, init]) => authorizationOf(init) !== null)).toEqual([]);
  });

  it("forgets the user, so the next one never sees the old username", async () => {
    let answerBob = () => {};
    stubApi({
      "/api/users/me": async (init) => {
        if (authorizationOf(init) === "Bearer bob-token") {
          await new Promise<void>((resolve) => (answerBob = resolve));
        }
        return currentUser(init);
      },
    });
    startSession("alice-token");
    const user = userEvent.setup();
    renderApp("/");
    expect(await header().findByRole("link", { name: "alice" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Log out" }));
    await user.click(header().getByRole("link", { name: "Log in" }));
    await sendLoginForm(user, "bob");

    expect(await findPage("Catalogue")).toBeInTheDocument();
    expect(headerLinkNames()).toEqual(["diskbro", "Catalogue", "Rankings", "Profile"]);
    answerBob();
    expect(await header().findByRole("link", { name: "bob" })).toBeInTheDocument();
  });
});

describe("refused token", () => {
  it("on /profile opens the login page and says that the session expired", async () => {
    stubApi({ "/api/users/me": failWith(401) });
    startSession("alice-token");

    renderApp("/profile");

    expect(await findPage("Log in")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(EXPIRED);
    expect(getToken()).toBeNull();
  });

  it("on the catalogue logs the user out and leaves the page open", async () => {
    stubApi({ "/api/users/me": failWith(401) });
    startSession("alice-token");

    renderApp("/");

    expect(await header().findByRole("link", { name: "Log in" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Catalogue" })).toBeInTheDocument();
    expect(getToken()).toBeNull();
  });

  it("on the catalogue does not show the expired message on a later visit to /profile", async () => {
    stubApi({ "/api/users/me": failWith(401) });
    startSession("alice-token");

    const { unmount } = renderApp("/");
    expect(await header().findByRole("link", { name: "Log in" })).toBeInTheDocument();
    unmount();

    renderApp("/profile");

    expect(await findPage("Log in")).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("does not stop a page that is still loading", async () => {
    let answerAlbum = () => {};
    stubApi({
      "/api/users/me": failWith(401),
      "/api/albums/1": async () => {
        await new Promise<void>((resolve) => (answerAlbum = resolve));
        return failWith(404)({});
      },
    });
    startSession("alice-token");

    renderApp("/albums/1");
    expect(await header().findByRole("link", { name: "Log in" })).toBeInTheDocument();
    answerAlbum();

    expect(await findPage("Album not found")).toBeInTheDocument();
  });
});

it.each([
  ["a 500", failWith(500)],
  ["no answer", noAnswer],
])("keeps the user logged in after %s", async (_name, answer) => {
  const fetchMock = stubApi({ "/api/users/me": answer });
  startSession("alice-token");

  renderApp("/profile");
  await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled());
  await act(() => Promise.resolve());

  expect(screen.getByRole("heading", { level: 1, name: "Profile" })).toBeInTheDocument();
  expect(header().getByRole("button", { name: "Log out" })).toBeInTheDocument();
  expect(getToken()).toBe("alice-token");
});

describe("another tab", () => {
  it("logs this one in and out", async () => {
    stubApi();
    renderApp("/");

    changeTokenInAnotherTab("alice-token");
    expect(await header().findByRole("link", { name: "alice" })).toBeInTheDocument();

    changeTokenInAnotherTab(null);
    expect(headerLinkNames()).toEqual(["diskbro", "Catalogue", "Rankings", "Log in", "Register"]);
  });

  it("opens the login page here when it finds that the session expired", async () => {
    stubApi();
    startSession("alice-token");
    renderApp("/profile");
    expect(await findPage("Profile")).toBeInTheDocument();

    localStorage.setItem("diskbro.expired", "true");
    changeTokenInAnotherTab(null);

    expect(await findPage("Log in")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(EXPIRED);
    await sendLoginForm(userEvent.setup());
    expect(await findPage("Profile")).toBeInTheDocument();
  });

  it("opens the catalogue here when it logs out", async () => {
    stubApi();
    startSession("alice-token");
    renderApp("/profile");
    expect(await findPage("Profile")).toBeInTheDocument();

    changeTokenInAnotherTab(null);

    expect(await findPage("Catalogue")).toBeInTheDocument();
  });

  it("changes the user of this one", async () => {
    stubApi();
    startSession("alice-token");
    renderApp("/");
    expect(await header().findByRole("link", { name: "alice" })).toBeInTheDocument();

    changeTokenInAnotherTab("bob-token");

    expect(header().queryByRole("link", { name: "alice" })).not.toBeInTheDocument();
    expect(await header().findByRole("link", { name: "bob" })).toBeInTheDocument();
  });
});
