"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
export function useApi<T = any>(path: string | null) {
  const [data, setData] = useState<T | null>(null); const [error, setError] = useState(""); const [loading, setLoading] = useState(!!path);
  const reload = useCallback(async () => {
    if (!path) return; setLoading(true); setError("");
    try { setData(await api<T>(path)); } catch (e: any) { setError(e.message); } finally { setLoading(false); }
  }, [path]);
  useEffect(() => { reload(); }, [reload]);
  return { data, error, loading, reload, setData };
}
