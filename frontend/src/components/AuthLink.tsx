import type { ReactNode } from "react";
import { matchPath, NavLink, useLocation } from "react-router";

import { type LoginState, pathOf, readLoginState } from "../auth/loginState";

type AuthLinkProps = {
  to: "/login" | "/register";
  className: string;
  children: ReactNode;
};

/** A link to the login or registration page that brings the user back here afterwards. */
export function AuthLink({ to, className, children }: AuthLinkProps) {
  const location = useLocation();
  const isOnAuthPage = ["/login", "/register"].some((path) => matchPath(path, location.pathname));
  // Between the two pages, the page to return to stays the same and the notice is dropped.
  const state: LoginState = {
    from: isOnAuthPage ? readLoginState(location.state).from : pathOf(location),
  };

  // With `replace`, "Back" after the login does not go through these pages.
  return (
    <NavLink to={to} state={state} replace={isOnAuthPage} className={className}>
      {children}
    </NavLink>
  );
}
