// `TOKEN_KEY` in `e2e/conftest.py` has the same value: change them together.
const TOKEN_KEY = "diskbro.token";
// Stored next to the token, so that the other tabs can tell an expired session from a logout.
const EXPIRED_KEY = "diskbro.expired";

const listeners = new Set<() => void>();

/** Read from `localStorage` every time, so that all open tabs always use the same token. */
export function getToken(): string | null {
  return read(TOKEN_KEY);
}

export function startSession(token: string): void {
  localStorage.removeItem(EXPIRED_KEY);
  localStorage.setItem(TOKEN_KEY, token);
  notifyListeners();
}

export function endSession(): void {
  localStorage.removeItem(EXPIRED_KEY);
  localStorage.removeItem(TOKEN_KEY);
  notifyListeners();
}

/**
 * End the session because the server refused its token. Does nothing when the stored token is
 * another one: a late answer to an old session must not log out the user who logged in after it.
 */
export function expireSession(refusedToken: string): void {
  if (getToken() !== refusedToken) return;
  // Before the token: the other tabs react to the change of the token, and then read this.
  localStorage.setItem(EXPIRED_KEY, "true");
  localStorage.removeItem(TOKEN_KEY);
  notifyListeners();
}

/** Whether the last session ended because the server refused its token, not with a logout. */
export function hasExpired(): boolean {
  return read(EXPIRED_KEY) !== null;
}

/** Call `listener` when a session starts or ends, in this tab or in another one. */
export function subscribeToSession(listener: () => void): () => void {
  // The browser sends this event only to the other tabs, not to the one that changed the token.
  function handleStorage(event: StorageEvent) {
    // The key is null when the whole storage was cleared.
    if (event.key === TOKEN_KEY || event.key === null) listener();
  }

  listeners.add(listener);
  window.addEventListener("storage", handleStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", handleStorage);
  };
}

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    // The browser blocks the site's storage: nobody can log in, but the public pages must work.
    return null;
  }
}

function notifyListeners(): void {
  for (const listener of listeners) listener();
}
