import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { Button, Field, Input, Modal } from "@/components/ui";
import { useSis } from "@/hooks/useSis";
import { api } from "@/lib/api";
import type { SI } from "@/lib/types";

const LIENS = [
  { to: "/", label: "Tableau de bord", fin: true },
  { to: "/direction", label: "Direction" },
  { to: "/actions", label: "Plan d'actions" },
  { to: "/projets", label: "Projets" },
  { to: "/conformite", label: "Conformité NIS2" },
  { to: "/has", label: "Certification HAS" },
  { to: "/risques", label: "Risques" },
  { to: "/audits", label: "Audits" },
  { to: "/ged", label: "GED" },
  { to: "/preuves", label: "Preuves" },
  { to: "/cartographie", label: "Cartographie" },
  { to: "/admin", label: "Administration" },
];

export default function Layout() {
  const { me, deconnexion } = useAuth();
  const navigate = useNavigate();
  const { sis, siActif, setSiActif } = useSis();
  const [modaleMotDePasse, setModaleMotDePasse] = useState(false);
  const [rechercheSi, setRechercheSi] = useState("");
  const recherche = rechercheSi.trim().toLowerCase();
  const sisFiltres = recherche ? sis.filter((s: SI) => s.nom.toLowerCase().includes(recherche)) : sis;

  return (
    <div className="flex min-h-screen">
      <aside className="flex w-60 shrink-0 flex-col bg-slate-900 text-slate-200">
        <div className="border-b border-slate-700 px-4 py-4">
          <div className="text-lg font-bold text-white">PilotageSI</div>
          <div className="text-2xs text-slate-400">DSI Santé &amp; Médico-social</div>
        </div>
        <div className="border-b border-slate-700 px-4 py-3">
          <span className="mb-1 block text-2xs uppercase tracking-wide text-slate-400">SI actif</span>
          <input
            type="search"
            value={rechercheSi}
            onChange={(e) => setRechercheSi(e.target.value)}
            placeholder="Rechercher un SI"
            className="mb-2 w-full rounded-md border border-slate-600 bg-slate-800 px-2 py-1.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-primary focus:outline-none"
          />
          <div className="max-h-64 space-y-0.5 overflow-y-auto pr-1">
            <button
              type="button"
              onClick={() => setSiActif(null)}
              className={
                `flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-sm ` +
                (siActif == null ? "bg-slate-700 font-semibold text-white" : "text-slate-300 hover:bg-slate-800")
              }
            >
              Tous les SI
            </button>
            {sisFiltres.map((s: SI) => (
              <button
                key={s.id}
                type="button"
                onClick={() => setSiActif(s.id)}
                title={s.nom}
                className={
                  `flex w-full items-start gap-2 rounded px-2 py-1.5 text-left text-sm break-words ` +
                  (siActif === s.id ? "bg-slate-700 font-semibold text-white" : "text-slate-300 hover:bg-slate-800")
                }
              >
                <span className={`mt-0.5 shrink-0 text-2xs ${siActif === s.id ? "text-white" : "text-transparent"}`}>✔</span>
                <span className="leading-snug">{s.nom}</span>
              </button>
            ))}
            {sisFiltres.length === 0 && (
              <div className="px-2 py-1 text-2xs text-slate-500">Aucun SI trouvé</div>
            )}
          </div>
        </div>
        <nav className="flex-1 overflow-y-auto py-2">
          {LIENS.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.fin}
              className={({ isActive }) =>
                `block px-4 py-2 text-sm ${isActive ? "bg-slate-700 font-semibold text-white" : "hover:bg-slate-800"}`
              }
            >
              {l.label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-slate-700 px-4 py-3 text-2xs">
          <div className="text-slate-300">{me?.prenom} {me?.nom}</div>
          <div className="text-slate-500">{me?.email}</div>
          <div className="mt-1 text-slate-400">Rôle : {me?.role}</div>
          <button
            className="mt-2 block rounded bg-slate-700 px-2 py-1 text-slate-200 hover:bg-slate-600"
            onClick={() => setModaleMotDePasse(true)}
          >
            Mon mot de passe
          </button>
          <button
            className="mt-1 block rounded bg-slate-700 px-2 py-1 text-slate-200 hover:bg-slate-600"
            onClick={() => {
              deconnexion();
              navigate("/login");
            }}
          >
            Se déconnecter
          </button>
        </div>
      </aside>
      <ModaleMotDePasse open={modaleMotDePasse} onClose={() => setModaleMotDePasse(false)} />
      <main className="flex-1 overflow-x-hidden p-6">
        <Outlet />
      </main>
    </div>
  );
}

function ModaleMotDePasse({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [actuel, setActuel] = useState("");
  const [nouveau, setNouveau] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [succes, setSucces] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setActuel("");
      setNouveau("");
      setConfirmation("");
      setErreur(null);
      setSucces(null);
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    setSucces(null);
    if (nouveau !== confirmation) {
      setErreur("La confirmation ne correspond pas au nouveau mot de passe");
      return;
    }
    try {
      await api.post("/auth/change-password", {
        mot_de_passe_actuel: actuel,
        nouveau_mot_de_passe: nouveau,
      });
      setSucces("Mot de passe modifié avec succès");
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Modifier mon mot de passe" onClose={onClose}>
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Mot de passe actuel">
          <Input type="password" value={actuel} onChange={(e) => setActuel(e.target.value)} required />
        </Field>
        <Field label="Nouveau mot de passe (10 caractères minimum, lettres et chiffres)">
          <Input type="password" value={nouveau} onChange={(e) => setNouveau(e.target.value)} required minLength={10} />
        </Field>
        <Field label="Confirmer le nouveau mot de passe">
          <Input type="password" value={confirmation} onChange={(e) => setConfirmation(e.target.value)} required minLength={10} />
        </Field>
        {erreur && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{erreur}</p>}
        {succes && <p className="rounded bg-green-50 px-3 py-2 text-sm text-green-700">{succes}</p>}
        <div className="flex justify-end gap-2 pt-1">
          <Button type="button" variant="secondary" onClick={onClose}>Fermer</Button>
          <Button type="submit">Enregistrer</Button>
        </div>
      </form>
    </Modal>
  );
}
