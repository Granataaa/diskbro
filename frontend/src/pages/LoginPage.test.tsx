import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { describe, expect, it, vi } from "vitest";

import { getToken } from "../auth/session";
import { LoginPage } from "./LoginPage";

/** Stands for the registration page, and shows the state it receives. */
function ReceivedState() {
  return <p>{JSON.stringify(useLocation().state)}</p>;
}

function renderLoginPage(state?: unknown) {
  render(
    <MemoryRouter initialEntries={[{ pathname: "/login", state }]}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<ReceivedState />} />
      </Routes>
    </MemoryRouter>,
  );
  return userEvent.setup();
}

function stubFetch(answer: () => Promise<Response>) {
  const fetchMock = vi.fn<(url: string, init: RequestInit) => Promise<Response>>(answer);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function failWith(status: number) {
  // Not the real detail text: the page must decide on the status code.
  return () => Promise.resolve(Response.json({ detail: "No" }, { status }));
}

function submitButton() {
  return screen.getByRole("button", { name: "Log in" });
}

async function fillIn(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("Username"), "alice");
  await user.type(screen.getByLabelText("Password"), "Bluetrain!");
}

describe("login", () => {
  it("sends the username and password and starts the session", async () => {
    const fetchMock = stubFetch(() =>
      Promise.resolve(Response.json({ access_token: "alice-token", token_type: "bearer" })),
    );
    const user = renderLoginPage();
    await fillIn(user);

    await user.click(submitButton());

    await vi.waitFor(() => expect(getToken()).toBe("alice-token"));
    expect(fetchMock.mock.calls.map(([url, init]) => [url, init.method, init.body])).toEqual([
      ["/api/auth/login", "POST", '{"username":"alice","password":"Bluetrain!"}'],
    ]);
  });

  it("sends the form once when the button is clicked twice", async () => {
    const fetchMock = stubFetch(failWith(401));
    await fillIn(renderLoginPage());

    fireEvent.click(submitButton());
    expect(submitButton()).toHaveAttribute("aria-disabled", "true");
    // A browser takes the keyboard focus away from a button that is `disabled`; jsdom does not.
    expect(submitButton()).toBeEnabled();
    fireEvent.click(submitButton());

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it.each([
    ["a 401", failWith(401), "Wrong username or password"],
    ["a 429", failWith(429), "Too many failed logins, please try again in a few minutes"],
    ["a 500", failWith(500), "Something went wrong, please try again"],
    [
      "no answer",
      () => Promise.reject(new TypeError("Failed to fetch")),
      "Something went wrong, please try again",
    ],
  ])("shows an error after %s and keeps the form", async (_name, answer, text) => {
    stubFetch(answer);
    const user = renderLoginPage();
    await fillIn(user);

    await user.click(submitButton());

    expect(await screen.findByRole("alert")).toHaveTextContent(text);
    expect(screen.getByLabelText("Username")).toHaveValue("alice");
    expect(screen.getByLabelText("Password")).toHaveValue("Bluetrain!");
    expect(submitButton()).toHaveAttribute("aria-disabled", "false");
    expect(getToken()).toBeNull();
  });
});

describe("notice", () => {
  it.each([
    ["expired", "Your session has expired, please log in again"],
    ["created", "Account created, please log in"],
  ])("explains %s", (notice, text) => {
    renderLoginPage({ from: "/", notice });

    expect(screen.getByRole("status")).toHaveTextContent(text);
  });

  it("is absent when the page is opened directly", () => {
    renderLoginPage();

    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("gives way to an error", async () => {
    stubFetch(failWith(401));
    const user = renderLoginPage({ from: "/", notice: "expired" });

    await user.click(submitButton());

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});

describe("password field", () => {
  it("is shown and hidden with the mouse, and keeps its text", async () => {
    const fetchMock = stubFetch(failWith(401));
    const user = renderLoginPage();
    await fillIn(user);
    const password = screen.getByLabelText("Password");
    expect(password).toHaveAttribute("type", "password");

    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(password).toHaveAttribute("type", "text");
    expect(password).toHaveValue("Bluetrain!");

    await user.click(screen.getByRole("button", { name: "Hide password" }));
    expect(password).toHaveAttribute("type", "password");
    expect(password).toHaveValue("Bluetrain!");
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

it("links to the registration page with the page to return to and without the notice", async () => {
  const user = renderLoginPage({ from: "/rankings", notice: "expired" });

  await user.click(screen.getByRole("link", { name: "Register" }));

  expect(screen.getByText('{"from":"/rankings"}')).toBeInTheDocument();
});
