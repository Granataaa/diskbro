import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useEffect } from "react";
import { Link, NavigationType, useNavigationType, useParams } from "react-router";

import { type AlbumDetail, albumQueryOptions, type Track } from "../api/albums";
import { AlbumCover } from "../components/AlbumCover";
import { DiscogsLink } from "../components/DiscogsLink";
import { TryAgainButton } from "../components/TryAgainButton";
import { MyRating } from "../rating/MyRating";
import { SimilarAlbums } from "../similar/SimilarAlbums";
import { ratingText } from "../utils/ratingText";

const PAGE_HEADING = "text-2xl font-bold";
const SECTION_HEADING = "text-lg font-bold";
const LINK = "text-indigo-700 hover:underline";

export function AlbumPage() {
  const { id = "" } = useParams();
  const { data: album, isPending, refetch } = useQuery(albumQueryOptions(id));
  const navigationType = useNavigationType();

  useEffect(() => {
    // The router keeps the scroll position of the page before. After a reload or "Back", the
    // browser restores the right one by itself.
    if (navigationType !== NavigationType.Pop) window.scrollTo(0, 0);
  }, [id, navigationType]);

  // The data comes before the status: when a later request fails, the album loaded before is still
  // in `data` and stays on the page.
  if (album) {
    return <AlbumContent album={album} />;
  }
  if (album === null) {
    return (
      <>
        <h1 className={PAGE_HEADING}>Album not found</h1>
        <p className="mt-4">
          <Link to="/" className={LINK}>
            Back to the catalogue
          </Link>
        </p>
      </>
    );
  }
  if (isPending) {
    return <p>Loading…</p>;
  }
  return (
    <>
      <h1 className={PAGE_HEADING}>Could not load the album</h1>
      <TryAgainButton onClick={() => void refetch()} />
    </>
  );
}

function AlbumContent({ album }: { album: AlbumDetail }) {
  return (
    <>
      <div className="flex flex-col gap-8 sm:flex-row">
        {/* shrink-0: a long track title must not make the cover smaller. */}
        <div className="w-full max-w-xs shrink-0">
          <AlbumCover key={album.cover_url} url={album.cover_url} title={album.title} />
        </div>
        <div className="min-w-0 flex-1">
          <h1 className={`${PAGE_HEADING} wrap-anywhere`}>{album.title}</h1>
          <p className="text-lg wrap-anywhere text-gray-700">{album.artist}</p>
          <dl className="mt-4 space-y-2">
            {album.year !== null && <InfoRow name="Year">{album.year}</InfoRow>}
            {album.genres.length > 0 && (
              <InfoRow name="Genres">
                <ul className="flex flex-wrap gap-2">
                  {album.genres.map((genre, index) => (
                    <li key={index} className="rounded-full bg-gray-200 px-3 py-0.5 text-sm">
                      {genre}
                    </li>
                  ))}
                </ul>
              </InfoRow>
            )}
            {album.label !== null && <InfoRow name="Label">{album.label}</InfoRow>}
          </dl>
          {album.discogs_id !== null && (
            <p className="mt-4 text-sm">
              <DiscogsLink href={`https://www.discogs.com/release/${album.discogs_id}`} />
            </p>
          )}
          <section className="mt-8">
            <h2 className={SECTION_HEADING}>Rating</h2>
            <p className="mt-2">{ratingText(album.average_rating, album.rating_count)}</p>
            <MyRating albumId={album.id} />
          </section>
          <section className="mt-8">
            <h2 className={SECTION_HEADING}>Tracklist</h2>
            {album.tracklist.length > 0 ? (
              <TrackTable tracks={album.tracklist} />
            ) : (
              <p className="mt-2">No tracklist available</p>
            )}
          </section>
        </div>
      </div>
      <section className="mt-8">
        <h2 className={SECTION_HEADING}>Similar albums</h2>
        <SimilarAlbums albumId={album.id} />
      </section>
    </>
  );
}

function InfoRow({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="flex gap-4">
      <dt className="w-16 shrink-0 text-gray-600">{name}</dt>
      <dd className="wrap-anywhere">{children}</dd>
    </div>
  );
}

function TrackTable({ tracks }: { tracks: Track[] }) {
  return (
    <table className="mt-2 w-full text-left">
      <thead className="text-sm text-gray-600">
        <tr>
          <th scope="col" className="py-2 pr-4">
            Position
          </th>
          <th scope="col" className="w-full py-2 pr-4">
            Title
          </th>
          <th scope="col" className="py-2">
            Duration
          </th>
        </tr>
      </thead>
      <tbody>
        {tracks.map((track, index) => (
          <tr key={index} className="border-t border-gray-200 align-top">
            <td className="py-2 pr-4">{track.position}</td>
            <td className="py-2 pr-4 wrap-anywhere">{track.title}</td>
            <td className="py-2">{track.duration}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
