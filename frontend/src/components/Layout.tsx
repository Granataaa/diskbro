import { Link, NavLink, Outlet } from "react-router";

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
          </nav>
        </div>
      </header>
      <main className={`${COLUMN} py-8`}>
        <Outlet />
      </main>
    </div>
  );
}
