import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  AlertTriangle, Award, Bell, Bug, Building2, ClipboardCheck, ClipboardList, FileSearch, FolderKanban,
  FolderOpen, LayoutDashboard, ListChecks, Milestone, Network, Scale, Settings, ShieldCheck,
} from "lucide-react";
import { useAuth } from "@/auth/AuthContext";
import { Button, Field, Input, Modal } from "@/components/ui";
import { useSis } from "@/hooks/useSis";
import { api } from "@/lib/api";
import type { SI } from "@/lib/types";

const LIENS = [
  { to: "/", label: "Tableau de bord", fin: true, Icone: LayoutDashboard },
  { to: "/alertes", label: "Mes alertes", Icone: Bell, badge: true },
  { to: "/direction", label: "Direction", Icone: Building2 },
  { to: "/actions", label: "Plan d'actions", Icone: ListChecks },
  { to: "/projets", label: "Projets", Icone: FolderKanban },
  { to: "/bluekango", label: "BlueKango", Icone: ClipboardList },
  { to: "/suivi-projets", label: "Suivi des projets", Icone: Milestone },
  { to: "/conformite", label: "Conformité NIS2", Icone: ShieldCheck },
  { to: "/has", label: "Certification HAS", Icone: Award },
  { to: "/risques", label: "Risques", Icone: AlertTriangle },
  { to: "/audits", label: "Audits", Icone: FileSearch },
  { to: "/ged", label: "GED", Icone: FolderOpen },
  { to: "/preuves", label: "Preuves", Icone: ClipboardCheck },
  { to: "/cartographie", label: "Cartographie", Icone: Network },
  { to: "/rgpd", label: "RGPD", Icone: Scale },
  { to: "/veille", label: "Veille CVE", Icone: Bug },
  { to: "/admin", label: "Administration", Icone: Settings },
];

export default function Layout() {
  const { me, deconnexion } = useAuth();
  const navigate = useNavigate();
  const { sis, siActif, setSiActif } = useSis();
  const [modaleMotDePasse, setModaleMotDePasse] = useState(false);
  const [nbAlertes, setNbAlertes] = useState<number | null>(null);
  const [rechercheSi, setRechercheSi] = useState("");
  const recherche = rechercheSi.trim().toLowerCase();
  const sisFiltres = recherche ? sis.filter((s: SI) => s.nom.toLowerCase().includes(recherche)) : sis;

  // Compteur d'alertes consolidées (badge du menu) — rafraîchi toutes les 5 min
  useEffect(() => {
    let annule = false;
    const charger = () =>
      api
        .get<{ total: number }>("/alertes")
        .then((r) => !annule && setNbAlertes(r.total))
        .catch(() => undefined);
    charger();
    const id = window.setInterval(charger, 5 * 60 * 1000);
    return () => {
      annule = true;
      window.clearInterval(id);
    };
  }, []);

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
        <nav className="flex-1 overflow-y-auto px-2 py-3">
          <div className="mb-1 px-2 text-2xs font-semibold uppercase tracking-wider text-slate-500">Pilotage</div>
          {LIENS.slice(0, 7).map((l) => (
            <LienNav key={l.to} lien={l} badge={nbAlertes ?? undefined} />
          ))}
          <div className="mb-1 mt-3 px-2 text-2xs font-semibold uppercase tracking-wider text-slate-500">Sécurité &amp; conformité</div>
          {LIENS.slice(7, 15).map((l) => (
            <LienNav key={l.to} lien={l} badge={nbAlertes ?? undefined} />
          ))}
          <div className="mb-1 mt-3 px-2 text-2xs font-semibold uppercase tracking-wider text-slate-500">Système</div>
          {LIENS.slice(15).map((l) => (
            <LienNav key={l.to} lien={l} badge={nbAlertes ?? undefined} />
          ))}
        </nav>
        <div className="border-t border-slate-700 px-3 py-3 text-2xs">
          <div className="mb-2 flex items-center gap-2 rounded-md bg-slate-800/60 p-2">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-bold text-white">
              {`${me?.prenom ?? ""} ${me?.nom ?? ""}`.trim().split(" ").map((p) => p[0]).join("").slice(0, 2).toUpperCase() || "?"}
            </div>
            <div className="min-w-0">
              <div className="truncate text-xs font-semibold text-slate-200">{me?.prenom} {me?.nom}</div>
              <div className="truncate text-2xs text-slate-500">{me?.email}</div>
            </div>
          </div>
          <div className="mb-2 text-slate-400">Rôle : <span className="rounded bg-slate-700 px-1.5 py-0.5 font-mono text-slate-200">{me?.role}</span></div>
          <div className="mb-2 text-2xs text-slate-500">Version : <span className="font-mono">{__APP_VERSION__}</span></div>
          <div className="flex gap-2">
            <button
              className="flex-1 rounded-md bg-slate-700 px-2 py-1.5 text-slate-200 transition hover:bg-slate-600"
              onClick={() => setModaleMotDePasse(true)}
            >
              Mon mot de passe
            </button>
            <button
              className="flex-1 rounded-md bg-slate-700 px-2 py-1.5 text-slate-200 transition hover:bg-slate-600"
              onClick={() => {
                deconnexion();
                navigate("/login");
              }}
            >
              Déconnexion
            </button>
          </div>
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

function LienNav({ lien, badge }: { lien: { to: string; label: string; fin?: boolean; badge?: boolean; Icone: React.ComponentType<{ className?: string }> }; badge?: number }) {
  const { Icone } = lien;
  return (
    <NavLink
      to={lien.to}
      end={lien.fin}
      className={({ isActive }) =>
        `group relative flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm transition ` +
        (isActive
          ? "bg-primary/15 font-semibold text-white"
          : "text-slate-300 hover:bg-slate-800 hover:text-white")
      }
    >
      {({ isActive }) => (
        <>
          <span
            className={`absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r bg-primary ${isActive ? "" : "hidden"}`}
          />
          <Icone className={`h-4 w-4 shrink-0 ${isActive ? "text-primary" : "text-slate-400 group-hover:text-slate-200"}`} />
          <span className="flex-1 truncate">{lien.label}</span>
          {lien.badge && badge != null && badge > 0 && (
            <span className="ml-auto rounded-full bg-red-500 px-1.5 py-0.5 text-2xs font-bold text-white">{badge > 99 ? "99+" : badge}</span>
          )}
        </>
      )}
    </NavLink>
  );
}
