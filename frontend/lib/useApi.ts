"use client";
import { useEffect, useState } from "react";

/** Tiny fetch hook: re-runs when `key` changes and ignores stale responses. */
export function useApi<T>(fetcher: () => Promise<T>, key: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let live = true;
    setLoading(true);
    setError(null);
    fetcher()
      .then((d) => live && setData(d))
      .catch((e: Error) => live && setError(e.message || "Request failed"))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, key);
  return { data, error, loading };
}
