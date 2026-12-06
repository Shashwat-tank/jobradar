"use client";
import { useEffect, useState } from "react";

export function Loading({ label = "Loading" }: { label?: string }) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlow(true), 4000);
    return () => clearTimeout(t);
  }, []);
  return (
    <div className="notice">
      {label}...
      {slow && <div className="small" style={{ marginTop: 6 }}>The free API server sleeps when idle. Waking it can take up to a minute.</div>}
    </div>
  );
}

export function ErrorNote({ error }: { error: string }) {
  return <div className="notice error">Couldn&apos;t load this: {error}</div>;
}

export function DemoBanner({ sources }: { sources?: Record<string, number> }) {
  if (!sources || !sources.demo) return null;
  return (
    <div className="banner" role="status">
      <span aria-hidden>⚠</span>
      <span>
        Showing generated demo data ({sources.demo} sample postings). Real postings replace it once the daily pipeline runs.
      </span>
    </div>
  );
}
