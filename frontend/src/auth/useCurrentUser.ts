import { useQuery } from "@tanstack/react-query";

import { getCurrentUser } from "../api/auth";
import { useIsLoggedIn } from "./useIsLoggedIn";

/** The query of the logged-in user. It sends nothing while nobody is logged in. */
export function useCurrentUser() {
  const isLoggedIn = useIsLoggedIn();
  return useQuery({ queryKey: ["users", "me"], queryFn: getCurrentUser, enabled: isLoggedIn });
}
