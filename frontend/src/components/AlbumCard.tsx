import { Link } from "react-router";

import type { AlbumSummary } from "../api/albums";
import { AlbumCover } from "./AlbumCover";

export function AlbumCard({ album }: { album: AlbumSummary }) {
  return (
    <Link to={`/albums/${album.id}`} className="group block wrap-anywhere">
      <AlbumCover key={album.cover_url} url={album.cover_url} title={album.title} />
      <p className="mt-2 font-bold group-hover:underline">{album.title}</p>
      <p className="text-gray-700">{album.artist}</p>
      {album.year !== null && <p className="text-sm text-gray-600">{album.year}</p>}
      {album.average_rating !== null && <p className="text-sm">★ {album.average_rating}</p>}
    </Link>
  );
}
