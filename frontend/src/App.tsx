import { QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { Route, Routes } from "react-router";

import { createQueryClient } from "./api/queryClient";
import { Layout } from "./components/Layout";
import { AlbumPage } from "./pages/AlbumPage";
import { CataloguePage } from "./pages/CataloguePage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { RankingsPage } from "./pages/RankingsPage";

/** The router is in `main.tsx`, so that tests can render the app in a `MemoryRouter`. */
export function App() {
  const [queryClient] = useState(createQueryClient);

  return (
    <QueryClientProvider client={queryClient}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<CataloguePage />} />
          <Route path="rankings" element={<RankingsPage />} />
          <Route path="albums/:id" element={<AlbumPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </QueryClientProvider>
  );
}
