"use client";

import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "argus.recent-investigation-searches";
const MAX_ENTRIES = 6;

function read(): string[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string").slice(0, MAX_ENTRIES) : [];
  } catch {
    return [];
  }
}

function write(entries: string[]) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(entries));
  } catch {
    // Storage blocked (private mode, quota): recent searches are a
    // convenience only, so failing silently is correct here.
  }
}

/** Per-browser recent search queries. A convenience only: stored locally,
 * never sent anywhere, and empty on first render so server and client
 * markup always match. */
export function useRecentSearches() {
  const [recent, setRecent] = useState<string[]>([]);

  useEffect(() => {
    // Hydrate from storage after mount; storage does not exist on the server.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setRecent(read());
  }, []);

  const remember = useCallback((query: string) => {
    const trimmed = query.trim();
    if (!trimmed) return;
    setRecent((current) => {
      const next = [trimmed, ...current.filter((item) => item.toLowerCase() !== trimmed.toLowerCase())].slice(0, MAX_ENTRIES);
      write(next);
      return next;
    });
  }, []);

  const clear = useCallback(() => {
    write([]);
    setRecent([]);
  }, []);

  return { recent, remember, clear };
}
