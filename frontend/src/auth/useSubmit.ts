import { useRef, useState } from "react";

/**
 * Send a form with `action`, once at a time: a `submit` while `isSending` does nothing. Show it on
 * the submit button with `aria-disabled`, because `disabled` takes the keyboard focus away.
 *
 * Not TanStack Query's `useMutation`: it reports that it is sending a moment later, so two quick
 * clicks would both send the form, and it waits instead of failing when the browser is offline.
 */
export function useSubmit(action: () => Promise<void>) {
  const [isSending, setIsSending] = useState(false);
  // The state changes only at the next render: a second click could come before it.
  const isSendingNow = useRef(false);
  /** What `action` threw the last time, or `null`. */
  const [error, setError] = useState<unknown>(null);

  function submit(): void {
    if (isSendingNow.current) return;
    isSendingNow.current = true;
    setIsSending(true);
    setError(null);
    action()
      .catch((reason: unknown) => setError(reason))
      .finally(() => {
        isSendingNow.current = false;
        setIsSending(false);
      });
  }

  return { isSending, error, submit };
}
