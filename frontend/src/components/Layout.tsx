import { Link, NavLink, Outlet, useNavigate } from "react-router";

import { endSession } from "../auth/session";
import { useCurrentUser } from "../auth/useCurrentUser";
import { useIsLoggedIn } from "../auth/useIsLoggedIn";
import { AuthLink } from "./AuthLink";

const COLUMN = "mx-auto max-w-5xl px-4";
// NavLink sets aria-current="page" on the link of the current page.
const NAV_LINK =
  "text-indigo-700 hover:underline aria-[current=page]:font-bold aria-[current=page]:underline";

/** The header and the centred column shared by every page. */
export function Layout() {
  return (
    <div className="min-h-screen bg-gray-50 text-gray-900">
      <header className="border-b border-gray-200 bg-white">
        <div className={`${COLUMN} flex flex-wrap items-center gap-x-8 gap-y-2 py-4`}>
          <Link to="/" className="text-xl font-bold text-indigo-700">
            diskbro
          </Link>
          <nav className="flex flex-wrap gap-x-6 gap-y-2">
            <NavLink to="/" end className={NAV_LINK}>
              Catalogue
            </NavLink>
            <NavLink to="/rankings" className={NAV_LINK}>
              Rankings
            </NavLink>
            <SessionLinks />
          </nav>
        </div>
      </header>
      <main className={`${COLUMN} py-8`}>
        <Outlet />
      </main>
    </div>
  );
}

function SessionLinks() {
  const isLoggedIn = useIsLoggedIn();
  const { data: user } = useCurrentUser();
  const navigate = useNavigate();

  function logOut() {
    endSession();
    void navigate("/");
  }

  if (!isLoggedIn) {
    return (
      <>
        <AuthLink to="/login" className={NAV_LINK}>
          Log in
        </AuthLink>
        <AuthLink to="/register" className={NAV_LINK}>
          Register
        </AuthLink>
      </>
    );
  }
  return (
    <>
      <NavLink to="/profile" className={NAV_LINK}>
        {user?.username ?? "Profile"}
      </NavLink>
      <button type="button" onClick={logOut} className="text-indigo-700 hover:underline">
        Log out
      </button>
    </>
  );
}
