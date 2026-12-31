import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";

import { myScoreQueryOptions, removeMyScore, saveMyScore } from "../api/ratings";
import { getToken } from "../auth/session";
import { useToken } from "../auth/useToken";
import { AuthLink } from "../components/AuthLink";
import { TryAgainButton } from "../components/TryAgainButton";
import { useSubmit } from "../hooks/useSubmit";
import { StarInput } from "./StarInput";

/** The logged-in user's own rating of the album, to give, change or remove. */
export function MyRating({ albumId }: { albumId: number }) {
  const token = useToken();

  if (token === null) {
    return (
      <p className="mt-2">
        <AuthLink to="/login" className="text-indigo-700 hover:underline">
          Log in to rate this album
        </AuthLink>
      </p>
    );
  }
  // With this key, a choice never passes to another album or user.
  return <LoadedRating key={`${albumId} ${token}`} albumId={albumId} />;
}

function LoadedRating({ albumId }: { albumId: number }) {
  const { data: savedScore, isPending, refetch } = useQuery(myScoreQueryOptions(albumId));

  // The data comes before the status: when a later request fails, the score loaded before is still
  // in `data` and stays on the page.
  if (savedScore !== undefined) {
    return <RatingForm albumId={albumId} savedScore={savedScore} />;
  }
  if (isPending) {
    return <p className="mt-2">Loading your rating…</p>;
  }
  return (
    <>
      <p className="mt-2">Could not load your rating</p>
      <TryAgainButton onClick={() => void refetch()} />
    </>
  );
}

function RatingForm({ albumId, savedScore }: { albumId: number; savedScore: number | null }) {
  const queryClient = useQueryClient();
  /** The score chosen and not saved yet. */
  const [choice, setChoice] = useState<number | null>(null);
  // One for both buttons, so that they never send together.
  const { isSending, error, submit } = useSubmit(sendScore);
  const canSave = choice !== null && choice !== savedScore;
  const saveButton = useRef<HTMLButtonElement>(null);
  const removeButton = useRef<HTMLButtonElement>(null);

  /** `null` removes the rating. */
  async function sendScore(score: number | null): Promise<void> {
    const { queryKey } = myScoreQueryOptions(albumId);
    const token = getToken();
    await (score === null ? removeMyScore(albumId) : saveMyScore(albumId, score));
    // The average, the count and the rankings: everybody sees them, so also when the user has
    // changed.
    void queryClient.invalidateQueries({ queryKey: ["albums"] });
    void queryClient.invalidateQueries({ queryKey: ["rankings"] });
    // The cache now belongs to another user, whose request must not be cancelled either.
    if (getToken() !== token) return;
    // An answer to an older request must not undo this one.
    await queryClient.cancelQueries({ queryKey });
    // The button goes away with the rating, and the keyboard focus would be lost.
    if (score === null && document.activeElement === removeButton.current) {
      saveButton.current?.focus();
    }
    queryClient.setQueryData(queryKey, score);
    // `choice` is the one at the click: a star chosen while sending stays.
    setChoice((current) => (current === choice ? null : current));
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (canSave) submit(choice);
      }}
      className="mt-4 space-y-4"
    >
      <StarInput value={choice ?? savedScore} onChange={setChoice} />
      {error !== null && (
        <p role="alert" className="rounded bg-red-50 px-3 py-2 text-red-700">
          Something went wrong, please try again
        </p>
      )}
      <div className="flex flex-wrap items-center gap-4">
        {/* Not `disabled`, which would take the keyboard focus away from the button. */}
        <button
          ref={saveButton}
          type="submit"
          aria-disabled={isSending || !canSave}
          className="rounded bg-indigo-700 px-4 py-2 font-bold text-white hover:bg-indigo-800 aria-disabled:opacity-60"
        >
          Save
        </button>
        {savedScore !== null && (
          <button
            ref={removeButton}
            type="button"
            aria-disabled={isSending}
            onClick={() => submit(null)}
            className="text-indigo-700 hover:underline aria-disabled:opacity-60"
          >
            Remove rating
          </button>
        )}
      </div>
    </form>
  );
}
