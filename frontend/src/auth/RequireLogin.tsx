import { useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router";

import { type LoginState, pathOf } from "./loginState";
import { hasExpired } from "./session";
import { useIsLoggedIn } from "./useIsLoggedIn";

/** Layout route for the pages that only a logged-in user can open. */
export function RequireLogin() {
  const isLoggedIn = useIsLoggedIn();
  const [wasLoggedIn] = useState(isLoggedIn);
  const location = useLocation();

  if (isLoggedIn) return <Outlet />;

  // The user logged out on this page. React shows the end of the session before React Router
  // follows the `navigate("/")` of "Log out": without this, the login page would open instead.
  if (wasLoggedIn && !hasExpired()) return <Navigate to="/" replace />;

  const state: LoginState = { from: pathOf(location) };
  if (hasExpired()) state.notice = "expired";
  return <Navigate to="/login" replace state={state} />;
}
