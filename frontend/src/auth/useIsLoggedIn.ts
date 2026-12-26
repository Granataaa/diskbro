import { useSyncExternalStore } from "react";

import { getToken, subscribeToSession } from "./session";

export function useIsLoggedIn(): boolean {
  return useSyncExternalStore(subscribeToSession, getToken) !== null;
}
