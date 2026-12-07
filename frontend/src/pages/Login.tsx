import { useState } from "react";
import type { FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { Button, ErrorBanner, Field, Input } from "@/components/ui";

export default function Login() {
  const { connexion, connexionMfa } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("admin@local");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);
  const [etape, setEtape] = useState<"identifiants" | "otp">("identifiants");
  const [preAuth, setPreAuth] = useState("");
  const [code, setCode] = useState("");

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    setOccupe(true);
    try {
      const resultat = await connexion(email.trim(), motDePasse);
      if (resultat.statut === "mfa") {
        setPreAuth(resultat.preAuth);
        setEtape("otp");
        return;
      }
      navigate("/", { replace: true });
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Connexion impossible");
    } finally {
      setOccupe(false);
    }
  }

  async function soumettreOtp(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    setOccupe(true);
    try {
      await connexionMfa(preAuth, code.trim());
      navigate("/", { replace: true });
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Code invalide");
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
        {etape === "identifiants" ? (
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
        ) : (
          <form onSubmit={soumettreOtp} className="space-y-4">
            <p className="text-sm text-slate-600">
              Saisissez le code à 6 chiffres généré par votre application d'authentification.
            </p>
            <Field label="Code d'authentification (OTP)">
              <Input
                value={code}
                onChange={(e) => setCode(e.target.value)}
                required
                autoFocus
                inputMode="numeric"
                pattern="[0-9 ]*"
                maxLength={8}
                placeholder="123456"
                className="text-center font-mono text-lg tracking-widest"
                autoComplete="one-time-code"
              />
            </Field>
            <Button type="submit" className="w-full justify-center" disabled={occupe}>
              {occupe ? "Vérification…" : "Valider"}
            </Button>
            <button
              type="button"
              className="w-full text-center text-2xs text-slate-400 hover:text-primary"
              onClick={() => {
                setEtape("identifiants");
                setCode("");
                setErreur(null);
              }}
            >
              ← Revenir à la connexion
            </button>
          </form>
        )}
        <p className="mt-4 text-center text-2xs text-slate-400">
          Application locale — accès réservé aux personnels habilités.
        </p>
      </div>
    </div>
  );
}
