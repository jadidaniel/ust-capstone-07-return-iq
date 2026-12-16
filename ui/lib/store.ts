"use client";

import { useCallback, useSyncExternalStore } from "react";

const KEY = "returniq_active_upload";
const EVT = "returniq-active-upload";

function subscribe(cb: () => void) {
  window.addEventListener(EVT, cb);
  window.addEventListener("storage", cb);
  return () => {
    window.removeEventListener(EVT, cb);
    window.removeEventListener("storage", cb);
  };
}

function snapshot(): string | null {
  return localStorage.getItem(KEY);
}

/** Active upload id, persisted in localStorage and shared across components. */
export function useActiveUpload(): [number | null, (id: number | null) => void] {
  const raw = useSyncExternalStore(subscribe, snapshot, () => null);
  const set = useCallback((id: number | null) => {
    if (id === null) localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, String(id));
    window.dispatchEvent(new Event(EVT));
  }, []);
  const id = raw && Number.isFinite(Number(raw)) ? Number(raw) : null;
  return [id, set];
}
