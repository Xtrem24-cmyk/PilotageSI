import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { api, clearToken, setToken } from "@/lib/api";

export interface Me {
  id: number;
  email: string;
  nom: string;
  prenom: string | null;
  role: string;
  actif: boolean;
  si_ids: number[];
}

interface AuthState {
  me: Me | null;
  charge: boolean;
  connexion: (email: string, motDePasse: string) => Promise<{ statut: "ok" } | { statut: "mfa"; preAuth: string }>;
  connexionMfa: (preAuth: string, code: string) => Promise<void>;
  deconnexion: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [charge, setCharge] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("pilotagesi.token");
    if (!token) {
      setCharge(false);
      return;
    }
    api
      .get<Me>("/auth/me")
      .then(setMe)
      .catch(() => clearToken())
      .finally(() => setCharge(false));
  }, []);

  const connexion = useCallback(async (email: string, motDePasse: string): Promise<{ statut: "ok" } | { statut: "mfa"; preAuth: string }> => {
    const data = await api.post<{ access_token: string; mfa_requis?: boolean }>("/auth/login", { email, mot_de_passe: motDePasse });
    if (data.mfa_requis) return { statut: "mfa", preAuth: data.access_token };
    setToken(data.access_token);
    const profil = await api.get<Me>("/auth/me");
    setMe(profil);
    return { statut: "ok" };
  }, []);

  const connexionMfa = useCallback(async (preAuth: string, code: string) => {
    const data = await api.post<{ access_token: string }>("/auth/mfa/verifier", { pre_auth: preAuth, code });
    setToken(data.access_token);
    const profil = await api.get<Me>("/auth/me");
    setMe(profil);
  }, []);

  const deconnexion = useCallback(() => {
    clearToken();
    setMe(null);
  }, []);

  return <AuthContext.Provider value={{ me, charge, connexion, connexionMfa, deconnexion }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth hors AuthProvider");
  return ctx;
}
