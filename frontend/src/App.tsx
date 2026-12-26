import { type QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Route, Routes } from "react-router";

import { createQueryClient } from "./api/queryClient";
import { RequireLogin } from "./auth/RequireLogin";
import { RequireLogout } from "./auth/RequireLogout";
import { getToken, subscribeToSession } from "./auth/session";
import { Layout } from "./components/Layout";
import { AlbumPage } from "./pages/AlbumPage";
import { CataloguePage } from "./pages/CataloguePage";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RankingsPage } from "./pages/RankingsPage";
import { RegisterPage } from "./pages/RegisterPage";

/** The router is in `main.tsx`, so that tests can render the app in a `MemoryRouter`. */
export function App() {
  const [queryClient] = useState(createQueryClient);

  useEffect(() => subscribeToSession(() => forgetData(queryClient)), [queryClient]);

  return (
    <QueryClientProvider client={queryClient}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<CataloguePage />} />
          <Route path="rankings" element={<RankingsPage />} />
          <Route path="albums/:id" element={<AlbumPage />} />
          <Route element={<RequireLogout />}>
            <Route path="login" element={<LoginPage />} />
            <Route path="register" element={<RegisterPage />} />
          </Route>
          <Route element={<RequireLogin />}>
            <Route path="profile" element={<ProfilePage />} />
          </Route>
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </QueryClientProvider>
  );
}

/** Empty the cache when the session changes: a user must never see the data of the one before. */
function forgetData(queryClient: QueryClient): void {
  // After a logout, `resetQueries` would ask for the user's own data once more, without a token.
  if (getToken() === null) queryClient.removeQueries({ queryKey: ["users", "me"] });
  // Not `removeQueries` for the rest: it stops the requests of the open page without sending them
  // again, and the page would stay on "Loading…".
  void queryClient.resetQueries();
}
