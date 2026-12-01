import { useState } from "react";
import type { FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { Button, ErrorBanner, Field, Input } from "@/components/ui";

export default function Login() {
  const { connexion } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("admin@local");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    setOccupe(true);
    try {
      await connexion(email.trim(), motDePasse);
      navigate("/", { replace: true });
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Connexion impossible");
    } finally {
      setOccupe(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-900">
      <div className="w-full max-w-sm rounded-lg bg-white p-8 shadow-xl">
        <div className="mb-6 text-center">
          <div className="text-2xl font-bold text-slate-900">PilotageSI</div>
          <div className="text-sm text-slate-500">Pilotage DSI — Santé &amp; Médico-social</div>
        </div>
        <ErrorBanner message={erreur} />
        <form onSubmit={soumettre} className="space-y-4">
          <Field label="Adresse e-mail">
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus autoComplete="username" />
          </Field>
          <Field label="Mot de passe">
            <Input type="password" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} required autoComplete="current-password" />
          </Field>
          <Button type="submit" className="w-full justify-center" disabled={occupe}>
            {occupe ? "Connexion…" : "Se connecter"}
          </Button>
        </form>
        <p className="mt-4 text-center text-2xs text-slate-400">
          Application locale — accès réservé aux personnels habilités.
        </p>
      </div>
    </div>
  );
}
