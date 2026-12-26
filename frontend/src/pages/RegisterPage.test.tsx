import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { describe, expect, it, vi } from "vitest";

import { getToken } from "../auth/session";
import { RegisterPage } from "./RegisterPage";

const USERNAME_RULE = "3 to 30 characters: letters A-Z, digits, _ and -";
const PASSWORD_RULE =
  "8 to 64 characters, with at least one capital letter and one special character";

type Answer = () => Promise<Response>;

const created: Answer = () =>
  Promise.resolve(Response.json({ id: 1, username: "alice" }, { status: 201 }));

const loggedIn: Answer = () =>
  Promise.resolve(Response.json({ access_token: "alice-token", token_type: "bearer" }));

const noAnswer: Answer = () => Promise.reject(new TypeError("Failed to fetch"));

function failWith(status: number): Answer {
  // Not the real detail text: the page must decide on the status code.
  return () => Promise.resolve(Response.json({ detail: "No" }, { status }));
}

function stubApi({ register = created, login = loggedIn }: Record<string, Answer> = {}) {
  const fetchMock = vi.fn((url: string, init: RequestInit) => {
    expect(init.method).toBe("POST");
    return url === "/api/auth/register" ? register() : login();
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** Stands for the login page, and shows the state it receives. */
function ReceivedState() {
  return <p>{JSON.stringify(useLocation().state)}</p>;
}

function renderRegisterPage() {
  const state = { from: "/rankings" };
  render(
    <MemoryRouter initialEntries={[{ pathname: "/register", state }]}>
      <Routes>
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/login" element={<ReceivedState />} />
      </Routes>
    </MemoryRouter>,
  );
  return userEvent.setup();
}

function submitButton() {
  return screen.getByRole("button", { name: "Register" });
}

async function fillIn(user: ReturnType<typeof userEvent.setup>, values = {}) {
  const { username, password, confirmation } = {
    username: "alice",
    password: "Bluetrain!",
    confirmation: "Bluetrain!",
    ...values,
  };
  await user.type(screen.getByLabelText("Username"), username);
  await user.type(screen.getByLabelText("Password"), password);
  await user.type(screen.getByLabelText("Confirm password"), confirmation);
}

describe("registration", () => {
  it("creates the account, then logs in with the same details", async () => {
    const fetchMock = stubApi();
    const user = renderRegisterPage();
    await fillIn(user);

    await user.click(submitButton());

    await vi.waitFor(() => expect(getToken()).toBe("alice-token"));
    const body = '{"username":"alice","password":"Bluetrain!"}';
    expect(fetchMock.mock.calls.map(([url, init]) => [url, init.body])).toEqual([
      ["/api/auth/register", body],
      ["/api/auth/login", body],
    ]);
  });

  it("sends the form once when the button is clicked twice", async () => {
    const fetchMock = stubApi({ register: failWith(409) });
    await fillIn(renderRegisterPage());

    fireEvent.click(submitButton());
    expect(submitButton()).toHaveAttribute("aria-disabled", "true");
    fireEvent.click(submitButton());

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it.each([
    ["a 409", failWith(409), "This username is already taken"],
    ["a 500", failWith(500), "Something went wrong, please try again"],
    ["no answer", noAnswer, "Something went wrong, please try again"],
  ])("shows an error after %s and keeps the form", async (_name, register, text) => {
    const fetchMock = stubApi({ register });
    const user = renderRegisterPage();
    await fillIn(user);

    await user.click(submitButton());

    expect(await screen.findByRole("alert")).toHaveTextContent(text);
    expect(fetchMock).toHaveBeenCalledOnce();
    expect(screen.getByLabelText("Username")).toHaveValue("alice");
    expect(screen.getByLabelText("Password")).toHaveValue("Bluetrain!");
    expect(screen.getByLabelText("Confirm password")).toHaveValue("Bluetrain!");
    expect(submitButton()).toHaveAttribute("aria-disabled", "false");
  });

  it.each([
    ["a 500", failWith(500)],
    ["no answer", noAnswer],
  ])("opens the login page when only the login fails with %s", async (_name, login) => {
    stubApi({ login });
    const user = renderRegisterPage();
    await fillIn(user);

    await user.click(submitButton());

    expect(await screen.findByText('{"from":"/rankings","notice":"created"}')).toBeInTheDocument();
    expect(getToken()).toBeNull();
  });
});

describe("rules", () => {
  it("are shown before any mistake", () => {
    renderRegisterPage();

    expect(screen.getByLabelText("Username")).toHaveAccessibleDescription(USERNAME_RULE);
    expect(screen.getByLabelText("Password")).toHaveAccessibleDescription(PASSWORD_RULE);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it.each([
    ["username", { username: "al" }, "Username", "The username needs 3 to 30 characters"],
    [
      "password",
      { password: "Blue!", confirmation: "Blue!" },
      "Password",
      "The password needs 8 to 64 characters",
    ],
    [
      "confirmation",
      { confirmation: "Bluetrain?" },
      "Confirm password",
      "The passwords do not match",
    ],
  ])("stop a form with a wrong %s", async (_name, values, label, text) => {
    const fetchMock = stubApi();
    const user = renderRegisterPage();
    await fillIn(user, values);

    await user.click(submitButton());

    // Only one alert: the other fields are right.
    expect(await screen.findByRole("alert")).toHaveTextContent(text);
    expect(screen.getByLabelText(label)).toBeInvalid();
    expect(screen.getByLabelText(label)).toHaveAccessibleDescription(new RegExp(text));
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("show every mistake at once, and none after the form is corrected", async () => {
    const fetchMock = stubApi({ register: failWith(409) });
    const user = renderRegisterPage();
    await fillIn(user, { username: "al", password: "Blue!", confirmation: "Blue?" });

    await user.click(submitButton());

    expect(screen.getAllByRole("alert")).toHaveLength(3);
    expect(fetchMock).not.toHaveBeenCalled();

    for (const label of ["Username", "Password", "Confirm password"]) {
      await user.clear(screen.getByLabelText(label));
    }
    await fillIn(user);
    await user.click(submitButton());

    expect(await screen.findByRole("alert")).toHaveTextContent("This username is already taken");
  });
});

describe("password fields", () => {
  it("are shown and hidden together with the keyboard, and keep their text", async () => {
    const fetchMock = stubApi();
    const user = renderRegisterPage();
    await fillIn(user);
    const fields = [screen.getByLabelText("Password"), screen.getByLabelText("Confirm password")];
    for (const field of fields) expect(field).toHaveAttribute("type", "password");

    await user.tab();
    expect(screen.getByRole("button", { name: "Show password" })).toHaveFocus();
    await user.keyboard("{Enter}");
    for (const field of fields) expect(field).toHaveAttribute("type", "text");

    expect(screen.getByRole("button", { name: "Hide password" })).toHaveFocus();
    await user.keyboard(" ");
    for (const field of fields) {
      expect(field).toHaveAttribute("type", "password");
      expect(field).toHaveValue("Bluetrain!");
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

it("links to the login page with the page to return to", async () => {
  const user = renderRegisterPage();

  await user.click(screen.getByRole("link", { name: "Log in" }));

  expect(screen.getByText('{"from":"/rankings"}')).toBeInTheDocument();
});
