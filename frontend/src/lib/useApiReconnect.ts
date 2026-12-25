"use client";

import { useEffect, useRef } from "react";

import { subscribeApiReconnect } from "./api";

// Run a callback when the app switches from snapshot data back to the live API.
// Pages use this to replace bundled data with fresh live data.
export function useApiReconnect(callback: () => void): void {
  const latest = useRef(callback);

  useEffect(() => {
    latest.current = callback;
  }, [callback]);

  useEffect(() => subscribeApiReconnect(() => latest.current()), []);
}
