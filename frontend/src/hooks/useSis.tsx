import { createContext, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { api } from "@/lib/api";
import type { SI } from "@/lib/types";

interface SisState {
  sis: SI[];
  siActif: number | null;
  setSiActif: (id: number | null) => void;
}

const SisContext = createContext<SisState | null>(null);

const CLE = "pilotagesi.si_actif";

export function SisProvider({ children }: { children: ReactNode }) {
  const [sis, setSis] = useState<SI[]>([]);
  const [siActif, setSi] = useState<number | null>(() => {
    const v = localStorage.getItem(CLE);
    return v ? Number(v) : null;
  });

  useEffect(() => {
    api.get<SI[]>("/si").then(setSis).catch(() => setSis([]));
  }, []);

  const setSiActif = (id: number | null) => {
    setSi(id);
    if (id == null) localStorage.removeItem(CLE);
    else localStorage.setItem(CLE, String(id));
  };

  return <SisContext.Provider value={{ sis, siActif, setSiActif }}>{children}</SisContext.Provider>;
}

export function useSis(): SisState {
  const ctx = useContext(SisContext);
  if (!ctx) throw new Error("useSis hors SisProvider");
  return ctx;
}

export function siQuery(siActif: number | null, extra: Record<string, string> = {}): string {
  const params = new URLSearchParams(extra);
  if (siActif != null) params.set("si_id", String(siActif));
  const s = params.toString();
  return s ? `?${s}` : "";
}
