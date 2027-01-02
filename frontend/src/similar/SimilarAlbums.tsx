import { useQuery } from "@tanstack/react-query";

import { similarAlbumsQueryOptions } from "../api/albums";
import { AlbumCard } from "../components/AlbumCard";
import { DiscogsLink } from "../components/DiscogsLink";
import { TryAgainButton } from "../components/TryAgainButton";

/** The albums most similar to this one, or the reason why there are none. */
export function SimilarAlbums({ albumId }: { albumId: number }) {
  const { data: albums, isPending, refetch } = useQuery(similarAlbumsQueryOptions(albumId));

  // The data comes before the status: when a later request fails, the albums loaded before are
  // still in `data` and stay on the page.
  if (albums && albums.length > 0) {
    return (
      <>
        <ul className="mt-4 grid grid-cols-2 gap-6 sm:grid-cols-3 lg:grid-cols-5">
          {albums.map((album) => (
            <li key={album.id}>
              <AlbumCard album={album} />
            </li>
          ))}
        </ul>
        <p className="mt-8 text-sm">
          <DiscogsLink />
        </p>
      </>
    );
  }
  if (albums) {
    return <p className="mt-2">No similar albums found</p>;
  }
  if (isPending) {
    return <p className="mt-2">Loading…</p>;
  }
  return (
    <>
      <p className="mt-2">Could not load the similar albums</p>
      <TryAgainButton onClick={() => void refetch()} />
    </>
  );
}
