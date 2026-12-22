import { useEffect, useRef, useState } from "react";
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
  const champOtp = useRef<HTMLInputElement>(null);

  // Le champ OTP apparaît après une soumission async (SPA) : certains gestionnaires
  // de mots de passe ne le détectent qu'au focus — on le focus explicitement.
  useEffect(() => {
    if (etape === "otp") champOtp.current?.focus();
  }, [etape]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    setOccupe(true);
    try {
      if (etape === "otp") {
        await connexionMfa(preAuth, code.trim());
        navigate("/", { replace: true });
        return;
      }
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

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-900">
      <div className="w-full max-w-sm rounded-lg bg-white p-8 shadow-xl">
        <div className="mb-6 text-center">
          <div className="text-2xl font-bold text-slate-900">PilotageSI</div>
          <div className="text-sm text-slate-500">Pilotage DSI — Santé &amp; Médico-social</div>
        </div>
        <ErrorBanner message={erreur} />
        {/* Formulaire unique à deux étapes : les gestionnaires de mots de passe
            détectent le champ OTP ajouté dans le même formulaire et proposent
            l'auto-remplissage du code (autocomplete="one-time-code"). */}
        <form onSubmit={soumettre} className="space-y-4">
          <div className={etape === "otp" ? "hidden" : "space-y-4"}>
            <Field label="Adresse e-mail">
              <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="username" name="email" id="email" />
            </Field>
            <Field label="Mot de passe">
              <Input type="password" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} required autoComplete="current-password" name="password" id="password" />
            </Field>
          </div>
          {etape === "otp" && (
            <>
              <p className="text-sm text-slate-600">
                Saisissez le code à 6 chiffres généré par votre application d'authentification.
              </p>
              <Field label="Code d'authentification (OTP)">
                <Input
                  ref={champOtp}
                  type="text"
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/[\s-]/g, ""))}
                  required
                  autoFocus
                  inputMode="numeric"
                  enterKeyHint="done"
                  maxLength={6}
                  placeholder="123456"
                  name="otp"
                  id="otp"
                  autoComplete="one-time-code"
                  className="text-center font-mono text-lg tracking-widest"
                />
              </Field>
            </>
          )}
          <Button type="submit" className="w-full justify-center" disabled={occupe}>
            {occupe ? "Vérification…" : etape === "otp" ? "Valider le code" : "Se connecter"}
          </Button>
        </form>
        {etape === "otp" && (
          <button
            type="button"
            className="mt-4 w-full text-center text-2xs text-slate-400 hover:text-primary"
            onClick={() => {
              setEtape("identifiants");
              setCode("");
              setErreur(null);
            }}
          >
            ← Revenir à la connexion
          </button>
        )}
        <p className="mt-4 text-center text-2xs text-slate-400">
          Application locale — accès réservé aux personnels habilités.
        </p>
      </div>
    </div>
  );
}
