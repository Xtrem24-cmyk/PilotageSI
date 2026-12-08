import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import type { Projet } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import Kanban from "@/components/Kanban";
import { PRIORITES, STATUTS_PROJET, dateFr, euros, libelle } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

const COULEUR_STATUT: Record<string, string> = {
  en_cours: "bg-blue-100 text-blue-800",
  en_retard: "bg-red-100 text-red-800",
  termine: "bg-green-100 text-green-800",
  en_pause: "bg-yellow-100 text-yellow-800",
  ideation: "bg-slate-100 text-slate-600",
  annule: "bg-slate-100 text-slate-400",
};

const COULEUR_PRIORITE: Record<string, string> = {
  basse: "bg-slate-100 text-slate-600",
  moyenne: "bg-blue-100 text-blue-800",
  haute: "bg-orange-100 text-orange-800",
  critique: "bg-red-100 text-red-800",
};

export default function Projets() {
  const { siActif } = useSis();
  const [projets, setProjets] = useState<Projet[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [statut, setStatut] = useState("");
  const [creation, setCreation] = useState(false);
  const [edition, setEdition] = useState<Projet | null>(null);
  const [vue, setVue] = useState<"tableau" | "kanban">("tableau");
  const [groupe, setGroupe] = useState<"statut" | "priorite">("statut");

  const charger = useCallback(() => {
    setErreur(null);
    api
      .get<Projet[]>(`/projets${siQuery(siActif, statut ? { statut } : {})}`)
      .then(setProjets)
      .catch((e) => setErreur(e.message));
  }, [siActif, statut]);

  useEffect(charger, [charger]);

  async function deplacer(p: Projet, colonne: string) {
    try {
      if (groupe === "priorite") await api.patch(`/projets/${p.id}`, { priorite: colonne });
      else await api.patch(`/projets/${p.id}`, { statut: colonne });
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  const colonnes = [
    { key: "code", header: "Code", render: (p: Projet) => <span className="font-mono text-2xs">{p.code}</span> },
    { key: "nom", header: "Projet", render: (p: Projet) => <Link className="font-medium text-primary hover:underline" to={`/projets/${p.id}`}>{p.nom}</Link> },
    { key: "statut", header: "Statut", render: (p: Projet) => <Badge className={COULEUR_STATUT[p.statut] ?? ""}>{libelle(p.statut)}</Badge> },
    { key: "priorite", header: "Priorité", render: (p: Projet) => libelle(p.priorite) },
    { key: "avancement", header: "Avancement", render: (p: Projet) => (
      <div className="flex items-center gap-2">
        <div className="h-1.5 w-20 overflow-hidden rounded bg-slate-200">
          <div className="h-full bg-primary" style={{ width: `${p.avancement}%` }} />
        </div>
        <span className="text-2xs">{p.avancement} %</span>
      </div>
    ) },
    { key: "dates", header: "Période", render: (p: Projet) => <span className="text-2xs">{dateFr(p.date_debut)} → {dateFr(p.date_fin)}</span> },
    { key: "budget", header: "Budget prévu", render: (p: Projet) => euros(p.budget_prevu) },
    { key: "actions", header: "", render: (p: Projet) => (
      <div className="flex justify-end gap-1">
        <Button size="sm" variant="ghost" title="Modifier / renommer" onClick={() => setEdition(p)}>✎</Button>
      </div>
    ) },
  ];

  return (
    <div>
      <PageHeader
        title="Portefeuille projets"
        subtitle="Projets informatiques multi-sites avec avancement, budgets et priorités"
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => window.open("/api/v1/ops/exports/projets?format_export=xlsx", "_blank")}>Export Excel</Button>
            <Button onClick={() => setCreation(true)}>+ Nouveau projet</Button>
          </div>
        }
      />
      <ErrorBanner message={erreur} />
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="flex overflow-hidden rounded-md border border-border">
          <button
            className={`px-3 py-1.5 text-sm ${vue === "tableau" ? "bg-primary text-white" : "bg-white text-slate-600 hover:bg-slate-50"}`}
            onClick={() => setVue("tableau")}
          >
            Tableau
          </button>
          <button
            className={`px-3 py-1.5 text-sm ${vue === "kanban" ? "bg-primary text-white" : "bg-white text-slate-600 hover:bg-slate-50"}`}
            onClick={() => setVue("kanban")}
          >
            Kanban
          </button>
        </div>
        {vue === "kanban" && (
          <Field label="Colonnes">
            <Select value={groupe} onChange={(e) => setGroupe(e.target.value as "statut" | "priorite")} className="w-40">
              <option value="statut">Par statut</option>
              <option value="priorite">Par priorité</option>
            </Select>
          </Field>
        )}
      </div>
      <Card className="mb-4">
        <div className="flex items-end gap-3">
          <Field label="Statut">
            <Select value={statut} onChange={(e) => setStatut(e.target.value)} className="w-40">
              <option value="">Tous</option>
              {STATUTS_PROJET.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
            </Select>
          </Field>
          <span className="pb-2 text-2xs text-slate-400">{projets?.length ?? 0} projet(s)</span>
        </div>
      </Card>
      {vue === "kanban" ? (
        projets == null ? (
          <Spinner />
        ) : (
          <Card>
            <Kanban
              colonnes={(groupe === "priorite" ? PRIORITES : STATUTS_PROJET).map((s) => ({
                cle: s,
                titre: libelle(s),
                classe: groupe === "priorite" ? COULEUR_PRIORITE[s] : COULEUR_STATUT[s],
              }))}
              cartes={projets}
              cleColonne={(p) => (groupe === "priorite" ? p.priorite : p.statut)}
              carte={(p) => (
                <div className="space-y-1">
                  <Link className="font-medium leading-snug text-primary hover:underline" to={`/projets/${p.id}`} onClick={(e) => e.stopPropagation()}>
                    {p.nom}
                  </Link>
                  <div className="flex flex-wrap items-center gap-1">
                    {groupe !== "statut" && <Badge className={COULEUR_STATUT[p.statut] ?? ""}>{libelle(p.statut)}</Badge>}
                    {groupe !== "priorite" && <Badge className={COULEUR_PRIORITE[p.priorite] ?? ""}>{libelle(p.priorite)}</Badge>}
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="h-1.5 w-16 overflow-hidden rounded bg-slate-200">
                      <div className="h-full bg-primary" style={{ width: `${p.avancement}%` }} />
                    </div>
                    <span className="text-2xs text-slate-500">{p.avancement} %</span>
                  </div>
                  <div className="text-2xs text-slate-400">{euros(p.budget_prevu)}</div>
                </div>
              )}
              onDepot={deplacer}
              onClicCarte={(p) => setEdition(p)}
            />
          </Card>
        )
      ) : (
        <Card>
          {projets == null ? <Spinner /> : <DataTable columns={colonnes} rows={projets} keyOf={(p) => p.id} />}
        </Card>
      )}
      <FormulaireProjet open={creation} onClose={() => setCreation(false)} onEnregistre={charger} />
      <FormulaireProjet open={edition != null} initial={edition} onClose={() => setEdition(null)} onEnregistre={charger} />
      {/* Les projets ne sont pas supprimables : utiliser le statut « annulé » */}
    </div>
  );
}

function FormulaireProjet({ open, initial, onClose, onEnregistre }: { open: boolean; initial?: Projet | null; onClose: () => void; onEnregistre: () => void }) {
  const { sis, siActif } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    nom: "", description: "", date_debut: "", date_fin: "", budget_prevu: 0,
    priorite: "moyenne", statut: "en_cours", avancement: 0, si_ids: siActif ? [siActif] : [] as number[],
  });

  useEffect(() => {
    if (open) {
      setForm(initial ? {
        nom: initial.nom,
        description: initial.description ?? "",
        date_debut: initial.date_debut ?? "",
        date_fin: initial.date_fin ?? "",
        budget_prevu: initial.budget_prevu,
        priorite: initial.priorite,
        statut: initial.statut,
        avancement: initial.avancement,
        si_ids: initial.si_ids ?? [],
      } : { nom: "", description: "", date_debut: "", date_fin: "", budget_prevu: 0, priorite: "moyenne", statut: "en_cours", avancement: 0, si_ids: siActif ? [siActif] : [] });
      setErreur(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initial]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    const payload = { ...form, description: form.description || null, date_debut: form.date_debut || null, date_fin: form.date_fin || null };
    try {
      if (initial) {
        await api.patch(`/projets/${initial.id}`, payload);
      } else {
        await api.post("/projets", payload);
      }
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={initial ? "Modifier le projet" : "Nouveau projet"} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Nom du projet">
          <Input value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required maxLength={200} />
        </Field>
        <Field label="Description">
          <Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Date de début"><Input type="date" value={form.date_debut} onChange={(e) => setForm({ ...form, date_debut: e.target.value })} /></Field>
          <Field label="Date de fin"><Input type="date" value={form.date_fin} onChange={(e) => setForm({ ...form, date_fin: e.target.value })} /></Field>
          <Field label="Budget prévu (€)"><Input type="number" min={0} step={100} value={form.budget_prevu} onChange={(e) => setForm({ ...form, budget_prevu: Number(e.target.value) })} /></Field>
          <Field label="Priorité">
            <Select value={form.priorite} onChange={(e) => setForm({ ...form, priorite: e.target.value })}>
              {PRIORITES.map((p) => <option key={p} value={p}>{libelle(p)}</option>)}
            </Select>
          </Field>
          <Field label="Statut">
            <Select value={form.statut} onChange={(e) => setForm({ ...form, statut: e.target.value })}>
              {STATUTS_PROJET.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
            </Select>
          </Field>
          <Field label="Avancement (%)"><Input type="number" min={0} max={100} value={form.avancement} onChange={(e) => setForm({ ...form, avancement: Number(e.target.value) })} /></Field>
        </div>
        <Field label="SI concernés">
          <div className="flex flex-wrap gap-3 rounded-md border border-border p-2">
            {sis.map((s) => (
              <label key={s.id} className="flex items-center gap-1.5 text-sm">
                <input
                  type="checkbox"
                  checked={form.si_ids.includes(s.id)}
                  onChange={(e) => setForm({ ...form, si_ids: e.target.checked ? [...form.si_ids, s.id] : form.si_ids.filter((i) => i !== s.id) })}
                />
                {s.nom}
              </label>
            ))}
          </div>
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">{initial ? "Enregistrer" : "Créer"}</Button>
        </div>
      </form>
    </Modal>
  );
}
