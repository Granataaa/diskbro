import { Navigate, Outlet, useLocation } from "react-router";

import { readLoginState } from "./loginState";
import { useIsLoggedIn } from "./useIsLoggedIn";

/**
 * Layout route for the login and registration pages. It also moves the user on after a login: those
 * pages only start the session.
 */
export function RequireLogout() {
  const isLoggedIn = useIsLoggedIn();
  const location = useLocation();

  if (isLoggedIn) return <Navigate to={readLoginState(location.state).from} replace />;
  return <Outlet />;
}
