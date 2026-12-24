import { useState } from "react";

import { VinylRecord } from "./VinylRecord";

/** Needs `key={url}`: without it, a cover that failed leaves the vinyl on the next album. */
export function AlbumCover({ url, title }: { url: string | null; title: string }) {
  const [failed, setFailed] = useState(false);

  if (!url || failed) {
    return <VinylRecord className="aspect-square w-full" />;
  }
  return (
    <img
      src={url}
      alt={`Cover of ${title}`}
      onError={() => setFailed(true)}
      className="aspect-square w-full object-contain"
    />
  );
}
