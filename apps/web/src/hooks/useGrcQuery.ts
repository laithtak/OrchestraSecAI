"use client";

import { useEffect, useState } from "react";
import { grc } from "@/lib/grc";

type Result<T> = { path: string; key: string; data?: T; error?: unknown };

export function useGrcQuery<T>(path: string | null, revision = 0) {
  const key = path ? `${path}:${revision}` : "";
  const [result, setResult] = useState<Result<T> | null>(null);

  useEffect(() => {
    if (!path) return;
    let active = true;
    grc<T>(path).then(
      (data) => { if (active) setResult({ path, key, data }); },
      (error: unknown) => { if (active) setResult({ path, key, error }); },
    );
    return () => { active = false; };
  }, [key, path]);

  const current = result?.path === path ? result : null;
  return { data: current?.data, error: current?.error, loading: !!path && current?.key !== key };
}
