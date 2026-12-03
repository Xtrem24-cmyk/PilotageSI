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
  connexion: (email: string, motDePasse: string) => Promise<void>;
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

  const connexion = useCallback(async (email: string, motDePasse: string) => {
    const data = await api.post<{ access_token: string }>("/auth/login", { email, mot_de_passe: motDePasse });
    setToken(data.access_token);
    const profil = await api.get<Me>("/auth/me");
    setMe(profil);
  }, []);

  const deconnexion = useCallback(() => {
    clearToken();
    setMe(null);
  }, []);

  return <AuthContext.Provider value={{ me, charge, connexion, deconnexion }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth hors AuthProvider");
  return ctx;
}
