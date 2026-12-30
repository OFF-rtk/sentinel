"use client";

import { useEffect, useEffectEvent, useReducer } from "react";
import { useRouter } from "next/navigation";

const PAUSE = 2000; // milliseconds between an answer and the next question

/** Asks our own server for `url` again and again while the page is open. Logged out: goes to the login page.
 *  `onMissing`: there is no such thing, or it was taken away from whoever looks. The page has to drop what it showed.
 *  `pause`: for what changes slowly.
 *  Returns a function that asks at once, for after a change. */
export function usePolling<T>(url: string, onData: (data: T) => void, onMissing?: () => void, pause = PAUSE) {
  const router = useRouter();
  const [round, askNow] = useReducer((n: number) => n + 1, 0);
  const deliver = useEffectEvent(onData);
  const missing = useEffectEvent(() => onMissing?.());

  useEffect(() => {
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;

    const ask = async () => {
      try {
        const response = await fetch(url, { signal: stop.signal });
        if (response.status === 401) return router.replace("/login");
        if (response.status === 404 || response.status === 403) missing();
        if (response.status === 403) router.refresh(); // the server decides again whether this page is shown at all
        if (response.ok) deliver(await response.json());
      } catch {
        // The server is away for a moment, or the page was closed.
      }
      if (!stop.signal.aborted) timer = setTimeout(ask, pause);
    };
    ask();

    return () => {
      stop.abort();
      clearTimeout(timer);
    };
  }, [url, router, round, pause]);
  return askNow;
}
