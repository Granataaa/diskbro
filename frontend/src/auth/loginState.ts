import type { Path } from "react-router";

/**
 * What the login and registration pages receive. It travels in React Router's location state, not
 * in the page address, so that a link from another site cannot set it.
 */
export type LoginState = {
  /** The page to open after the login. */
  from: string;
  notice?: "expired" | "created";
};

/** Accepts anything, because a page opened directly has no state. */
export function readLoginState(state: unknown): LoginState {
  if (typeof state !== "object" || state === null) return { from: "/" };

  const loginState: LoginState = { from: "/" };
  if ("from" in state && isPageOfThisSite(state.from)) {
    loginState.from = state.from;
  }
  if ("notice" in state && (state.notice === "expired" || state.notice === "created")) {
    loginState.notice = state.notice;
  }
  return loginState;
}

export function pathOf({ pathname, search, hash }: Path): string {
  return pathname + search + hash;
}

/** React Router would open an outside address, and "//evil.example" is one despite its "/". */
function isPageOfThisSite(from: unknown): from is string {
  return (
    typeof from === "string" && from.startsWith("/") && originOf(from) === window.location.origin
  );
}

/** Not the static `parse` of `URL`: Safari has it only from version 18. */
function originOf(address: string): string | null {
  try {
    return new URL(address, window.location.origin).origin;
  } catch {
    return null;
  }
}
