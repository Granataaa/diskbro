import { useSyncExternalStore } from "react";

import { getToken, subscribeToSession } from "./session";

/** Unlike `useIsLoggedIn`, it also changes when another user takes the place of the first one. */
export function useToken(): string | null {
  return useSyncExternalStore(subscribeToSession, getToken);
}
