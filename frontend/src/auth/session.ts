const TOKEN_KEY = "diskbro.token";

const listeners = new Set<() => void>();
let expired = false;

/** Read from `localStorage` every time, so that all open tabs always use the same token. */
export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function startSession(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
  sessionChanged({ hasExpired: false });
}

export function endSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  sessionChanged({ hasExpired: false });
}

/**
 * End the session because the server refused its token. Does nothing when the stored token is
 * another one: a late answer to an old session must not log out the user who logged in after it.
 */
export function expireSession(refusedToken: string): void {
  if (getToken() !== refusedToken) return;
  localStorage.removeItem(TOKEN_KEY);
  sessionChanged({ hasExpired: true });
}

/** Whether the last session ended because the server refused its token, not with a logout. */
export function hasExpired(): boolean {
  return expired;
}

/** Call `listener` when a session starts or ends, in this tab or in another one. */
export function subscribeToSession(listener: () => void): () => void {
  // The browser sends this event only to the other tabs, not to the one that changed the token.
  function handleStorage(event: StorageEvent) {
    // The key is null when the whole storage was cleared.
    if (event.key !== TOKEN_KEY && event.key !== null) return;
    expired = false;
    listener();
  }

  listeners.add(listener);
  window.addEventListener("storage", handleStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", handleStorage);
  };
}

function sessionChanged(change: { hasExpired: boolean }): void {
  expired = change.hasExpired;
  for (const listener of listeners) listener();
}
