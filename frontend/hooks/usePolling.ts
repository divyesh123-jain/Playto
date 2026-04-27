"use client";

import { useEffect } from "react";

export function usePolling(callback: () => void, intervalMs = 5000) {
  useEffect(() => {
    callback();
    const id = setInterval(callback, intervalMs);
    return () => clearInterval(id);
  }, [callback, intervalMs]);
}
