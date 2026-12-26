import { describe, expect, it, vi } from "vitest";

import {
  endSession,
  expireSession,
  getToken,
  hasExpired,
  startSession,
  subscribeToSession,
} from "./session";

/** What the browser does in this tab when another tab changes `localStorage`. */
function changeStorageInAnotherTab(key: string, value: string | null) {
  if (value === null) {
    localStorage.removeItem(key);
  } else {
    localStorage.setItem(key, value);
  }
  window.dispatchEvent(new StorageEvent("storage", { key, newValue: value }));
}

describe("token", () => {
  it("is null before any login", () => {
    expect(getToken()).toBeNull();
  });

  it("is kept in localStorage from the start to the end of the session", () => {
    startSession("alice-token");
    expect(getToken()).toBe("alice-token");
    expect(localStorage.getItem("diskbro.token")).toBe("alice-token");

    endSession();
    expect(getToken()).toBeNull();
    expect(localStorage.getItem("diskbro.token")).toBeNull();
  });

  it("is null when the browser blocks the storage", () => {
    startSession("alice-token");
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new DOMException("Access is denied for this document", "SecurityError");
    });

    expect(getToken()).toBeNull();
  });

  it("follows a change made by another tab", () => {
    startSession("alice-token");

    changeStorageInAnotherTab("diskbro.token", "bob-token");

    expect(getToken()).toBe("bob-token");
  });
});

describe("expired session", () => {
  it("removes the refused token and remembers that the session expired", () => {
    startSession("alice-token");

    expireSession("alice-token");

    expect(getToken()).toBeNull();
    expect(hasExpired()).toBe(true);
  });

  it("is false when the browser blocks the storage", () => {
    startSession("alice-token");
    expireSession("alice-token");
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new DOMException("Access is denied for this document", "SecurityError");
    });

    expect(hasExpired()).toBe(false);
  });

  it("is remembered before the token is removed, which is what the other tabs react to", () => {
    startSession("alice-token");
    const seen: boolean[] = [];
    vi.spyOn(Storage.prototype, "removeItem").mockImplementationOnce(() => seen.push(hasExpired()));

    expireSession("alice-token");

    expect(seen).toEqual([true]);
  });

  it("leaves a newer session as it is when an old token is refused", () => {
    startSession("bob-token");
    const listener = vi.fn();
    const unsubscribe = subscribeToSession(listener);

    expireSession("alice-token");
    unsubscribe();

    expect(getToken()).toBe("bob-token");
    expect(hasExpired()).toBe(false);
    expect(listener).not.toHaveBeenCalled();
  });

  it("does not count as expired when the token is refused after a logout", () => {
    startSession("alice-token");
    endSession();

    expireSession("alice-token");

    expect(hasExpired()).toBe(false);
  });

  it.each([
    ["a new login", () => startSession("bob-token")],
    ["a logout", () => endSession()],
  ])("is forgotten after %s", (_name, change) => {
    startSession("alice-token");
    expireSession("alice-token");

    change();

    expect(hasExpired()).toBe(false);
  });

  it("is known in another tab, and forgotten after a login there", async () => {
    // A second copy of the module shares only `localStorage` with the first, as another tab does.
    vi.resetModules();
    const otherTab = await import("./session");
    startSession("alice-token");

    expireSession("alice-token");
    expect(otherTab.hasExpired()).toBe(true);

    otherTab.startSession("bob-token");
    expect(hasExpired()).toBe(false);
  });
});

describe("listeners", () => {
  it("run after each change, when the new state can already be read", () => {
    const seen: [string | null, boolean][] = [];
    const unsubscribe = subscribeToSession(() => seen.push([getToken(), hasExpired()]));

    startSession("alice-token");
    endSession();
    startSession("bob-token");
    expireSession("bob-token");
    unsubscribe();

    expect(seen).toEqual([
      ["alice-token", false],
      [null, false],
      ["bob-token", false],
      [null, true],
    ]);
  });

  it("run when another tab logs in, logs out or clears the storage", () => {
    const listener = vi.fn();
    const unsubscribe = subscribeToSession(listener);

    changeStorageInAnotherTab("diskbro.token", "alice-token");
    expect(listener).toHaveBeenCalledTimes(1);

    changeStorageInAnotherTab("diskbro.token", null);
    expect(listener).toHaveBeenCalledTimes(2);

    window.dispatchEvent(new StorageEvent("storage", { key: null }));
    expect(listener).toHaveBeenCalledTimes(3);
    unsubscribe();
  });

  it("do not run when another tab changes something else", () => {
    const listener = vi.fn();
    const unsubscribe = subscribeToSession(listener);

    window.dispatchEvent(new StorageEvent("storage", { key: "theme", newValue: "dark" }));
    unsubscribe();

    expect(listener).not.toHaveBeenCalled();
  });

  it("do not run after they unsubscribe", () => {
    const listener = vi.fn();
    const unsubscribe = subscribeToSession(listener);

    unsubscribe();
    startSession("alice-token");
    changeStorageInAnotherTab("diskbro.token", null);

    expect(listener).not.toHaveBeenCalled();
  });
});
