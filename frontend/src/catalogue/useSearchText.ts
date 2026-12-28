import { useEffect, useState } from "react";
import { NavigationType, useLocation, useNavigationType, useSearchParams } from "react-router";

const TYPING_PAUSE_MS = 300;

type TypingState = { isTyping: true };

/**
 * The text of the search box, kept in step with `q` in the page address: the address follows the
 * box after a pause in typing, and the box follows the address when anything else changes it.
 */
export function useSearchText() {
  const [searchParams, setSearchParams] = useSearchParams();
  const location = useLocation();
  const navigationType = useNavigationType();
  const q = searchParams.get("q") ?? "";
  const [text, setText] = useState(q);
  const [seenKey, setSeenKey] = useState(location.key);

  // The address changed. Unless this hook changed it, after the user typed, the box follows it.
  if (location.key !== seenKey) {
    setSeenKey(location.key);
    if (!(navigationType === NavigationType.Replace && isTypingState(location.state))) setText(q);
  }

  useEffect(() => {
    if (text === q) return;
    const timer = setTimeout(() => {
      const next = new URLSearchParams(searchParams);
      if (text === "") next.delete("q");
      else next.set("q", text);
      next.delete("page");
      const state: TypingState = { isTyping: true };
      setSearchParams(next, { replace: true, state });
    }, TYPING_PAUSE_MS);
    return () => clearTimeout(timer);
  }, [text, q, searchParams, setSearchParams]);

  return [text, setText] as const;
}

function isTypingState(state: unknown): boolean {
  return typeof state === "object" && state !== null && "isTyping" in state;
}
