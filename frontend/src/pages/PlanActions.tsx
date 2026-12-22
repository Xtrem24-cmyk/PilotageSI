import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api } from "@/lib/api";
import type { Action } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import Kanban from "@/components/Kanban";
import type { ColonneKanban } from "@/components/Kanban";
import { ETATS_ACTION, PRIORITES, ORIGINES, dateFr, libelle, couleurStatutEval } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";
import { downloadFile } from "@/lib/api";

const COULEUR_PRIORITE: Record<string, string> = {
  basse: "bg-slate-100 text-slate-600",
  moyenne: "bg-blue-100 text-blue-800",
  haute: "bg-orange-100 text-orange-800",
  critique: "bg-red-100 text-red-800",
};

const COULEUR_ETAT: Record<string, string> = {
  a_faire: "bg-slate-200 text-slate-700",
  en_cours: "bg-blue-100 text-blue-800",
  bloquee: "bg-amber-100 text-amber-800",
  terminee: "bg-green-100 text-green-800",
  abandonnee: "bg-slate-100 text-slate-500",
  annulee: "bg-slate-100 text-slate-500",
};

type Groupe = "etat" | "priorite" | "origine";

function colonnesKanban(groupe: Groupe): ColonneKanban[] {
  if (groupe === "priorite") return PRIORITES.map((p) => ({ cle: p, titre: libelle(p), classe: COULEUR_PRIORITE[p] }));
  if (groupe === "origine") return ORIGINES.map((o) => ({ cle: o, titre: libelle(o) }));
  return ETATS_ACTION.map((e) => ({ cle: e, titre: libelle(e), classe: COULEUR_ETAT[e] }));
}

export default function PlanActions() {
  const { siActif } = useSis();
  const [actions, setActions] = useState<Action[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [filtres, setFiltres] = useState({ origine: "", etat: "", priorite: "", en_retard: false });
  const [edition, setEdition] = useState<Action | null>(null);
  const [creation, setCreation] = useState(false);
  const [vue, setVue] = useState<"tableau" | "kanban">("tableau");
  const [groupe, setGroupe] = useState<Groupe>("etat");

  const charger = useCallback(() => {
    const extra: Record<string, string> = {};
    if (filtres.origine) extra.origine = filtres.origine;
    if (filtres.etat) extra.etat = filtres.etat;
    if (filtres.priorite) extra.priorite = filtres.priorite;
    if (filtres.en_retard) extra.en_retard = "true";
    setErreur(null);
    api
      .get<Action[]>(`/actions${siQuery(siActif, extra)}`)
      // Les actions BlueKango sont traitées dans la rubrique dédiée « BlueKango »
      .then((liste) => setActions(liste.filter((a) => a.origine !== "bluekango")))
      .catch((e) => setErreur(e.message));
  }, [siActif, filtres]);

  useEffect(charger, [charger]);

  async function majEtat(a: Action, etat: string) {
    try {
      await api.patch(`/actions/${a.id}`, { etat, avancement: etat === "terminee" ? 100 : a.avancement });
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function deplacer(a: Action, colonne: string) {
    try {
      if (groupe === "etat") await api.patch(`/actions/${a.id}`, { etat: colonne, avancement: colonne === "terminee" ? 100 : a.avancement });
      else if (groupe === "priorite") await api.patch(`/actions/${a.id}`, { priorite: colonne });
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function supprimer(a: Action) {
    if (!window.confirm(`Supprimer l'action ${a.reference ?? a.libelle} ?`)) return;
    try {
      await api.del(`/actions/${a.id}`);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  const colonnes = [
    { key: "ref", header: "Réf.", render: (a: Action) => <span className="font-mono text-2xs">{a.reference ?? a.id}</span> },
    { key: "libelle", header: "Action", render: (a: Action) => <span className="font-medium">{a.libelle}</span> },
    { key: "origine", header: "Origine", render: (a: Action) => <Badge>{libelle(a.origine)}</Badge> },
    { key: "priorite", header: "Priorité", render: (a: Action) => <Badge className={COULEUR_PRIORITE[a.priorite] ?? ""}>{libelle(a.priorite)}</Badge> },
    { key: "cible", header: "Échéance", render: (a: Action) => dateFr(a.date_cible) },
    { key: "etat", header: "État", render: (a: Action) => (
      <Select value={a.etat} onChange={(e) => majEtat(a, e.target.value)} className="w-32 px-2 py-1 text-xs">
        {ETATS_ACTION.map((e) => <option key={e} value={e}>{libelle(e)}</option>)}
      </Select>
    ) },
    { key: "avancement", header: "Avancement", render: (a: Action) => (
      <div className="flex items-center gap-2">
        <div className="h-1.5 w-16 overflow-hidden rounded bg-slate-200">
          <div className="h-full bg-primary" style={{ width: `${a.avancement}%` }} />
        </div>
        <span className="text-2xs text-slate-500">{a.avancement} %</span>
      </div>
    ) },
    { key: "ops", header: "", render: (a: Action) => (
      <div className="flex gap-1">
        <Button size="sm" variant="secondary" onClick={(e) => { e.stopPropagation(); setEdition(a); }}>Modifier</Button>
        <Button size="sm" variant="ghost" onClick={(e) => { e.stopPropagation(); supprimer(a); }}>✕</Button>
      </div>
    ) },
  ];

  return (
    <div>
      <PageHeader
        title="Plan d'actions central"
        subtitle="Vue principale : toutes les actions, toutes origines confondues (projets, HAS, NIS2, audits, risques…)"
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => downloadFile("/ops/exports/actions?format_export=xlsx")}>Export Excel</Button>
            <Button onClick={() => setCreation(true)}>+ Nouvelle action</Button>
          </div>
        }
      />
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
            <Select value={groupe} onChange={(e) => setGroupe(e.target.value as Groupe)} className="w-40">
              <option value="etat">Par état</option>
              <option value="priorite">Par priorité</option>
              <option value="origine">Par origine</option>
            </Select>
          </Field>
        )}
      </div>
      <ErrorBanner message={erreur} />
      <Card className="mb-4">
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Origine">
            <Select value={filtres.origine} onChange={(e) => setFiltres({ ...filtres, origine: e.target.value })} className="w-44">
              <option value="">Toutes</option>
              {ORIGINES.map((o) => <option key={o} value={o}>{libelle(o)}</option>)}
            </Select>
          </Field>
          <Field label="État">
            <Select value={filtres.etat} onChange={(e) => setFiltres({ ...filtres, etat: e.target.value })} className="w-36">
              <option value="">Tous</option>
              {ETATS_ACTION.map((e) => <option key={e} value={e}>{libelle(e)}</option>)}
            </Select>
          </Field>
          <Field label="Priorité">
            <Select value={filtres.priorite} onChange={(e) => setFiltres({ ...filtres, priorite: e.target.value })} className="w-32">
              <option value="">Toutes</option>
              {PRIORITES.map((p) => <option key={p} value={p}>{libelle(p)}</option>)}
            </Select>
          </Field>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={filtres.en_retard} onChange={(e) => setFiltres({ ...filtres, en_retard: e.target.checked })} />
            En retard uniquement
          </label>
          <span className="pb-2 text-2xs text-slate-400">{actions?.length ?? 0} action(s)</span>
        </div>
      </Card>
      {vue === "kanban" ? (
        actions == null ? (
          <Spinner />
        ) : (
          <Card>
            <Kanban
              colonnes={colonnesKanban(groupe)}
              cartes={actions}
              cleColonne={(a) => (groupe === "priorite" ? a.priorite : groupe === "origine" ? a.origine : a.etat)}
              carte={(a) => (
                <div className="space-y-1">
                  <div className="font-medium leading-snug">{a.libelle}</div>
                  <div className="flex flex-wrap items-center gap-1">
                    {groupe !== "priorite" && <Badge className={COULEUR_PRIORITE[a.priorite] ?? ""}>{libelle(a.priorite)}</Badge>}
                    {groupe !== "etat" && <Badge className={COULEUR_ETAT[a.etat]}>{libelle(a.etat)}</Badge>}
                    {groupe !== "origine" && <Badge>{libelle(a.origine)}</Badge>}
                    <span className="text-2xs text-slate-400">{dateFr(a.date_cible)}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="h-1.5 w-16 overflow-hidden rounded bg-slate-200">
                      <div className="h-full bg-primary" style={{ width: `${a.avancement}%` }} />
                    </div>
                    <span className="text-2xs text-slate-500">{a.avancement} %</span>
                  </div>
                </div>
              )}
              onDepot={groupe === "origine" ? undefined : deplacer}
              onClicCarte={(a) => setEdition(a)}
            />
          </Card>
        )
      ) : (
        <Card>
          {actions == null ? <Spinner /> : <DataTable columns={colonnes} rows={actions} keyOf={(a) => a.id} />}
        </Card>
      )}
      <FormulaireAction
        open={creation || edition != null}
        action={edition}
        onClose={() => { setCreation(false); setEdition(null); }}
        onEnregistre={charger}
      />
    </div>
  );
}

function FormulaireAction({ open, action, onClose, onEnregistre }: {
  open: boolean;
  action: Action | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const { sis, siActif } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ libelle: "", description: "", origine: "manuel", priorite: "moyenne", date_cible: "", etat: "a_faire", avancement: 0, si_ids: [] as number[] });

  useEffect(() => {
    if (action) {
      setForm({
        libelle: action.libelle,
        description: action.description ?? "",
        origine: action.origine,
        priorite: action.priorite,
        date_cible: action.date_cible ?? "",
        etat: action.etat,
        avancement: action.avancement,
        si_ids: action.si_ids,
      });
    } else {
      setForm({ libelle: "", description: "", origine: "manuel", priorite: "moyenne", date_cible: "", etat: "a_faire", avancement: 0, si_ids: siActif ? [siActif] : [] });
    }
    setErreur(null);
  }, [action, open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    const payload = {
      ...form,
      date_cible: form.date_cible || null,
      description: form.description || null,
    };
    try {
      if (action) await api.patch(`/actions/${action.id}`, payload);
      else await api.post("/actions", payload);
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={action ? `Modifier l'action ${action.reference ?? ""}` : "Nouvelle action"} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Intitulé de l'action">
          <Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required maxLength={300} />
        </Field>
        <Field label="Description">
          <Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Origine">
            <Select value={form.origine} onChange={(e) => setForm({ ...form, origine: e.target.value })} disabled={!!action}>
              {ORIGINES.map((o) => <option key={o} value={o}>{libelle(o)}</option>)}
            </Select>
          </Field>
          <Field label="Priorité">
            <Select value={form.priorite} onChange={(e) => setForm({ ...form, priorite: e.target.value })}>
              {PRIORITES.map((p) => <option key={p} value={p}>{libelle(p)}</option>)}
            </Select>
          </Field>
          <Field label="État">
            <Select value={form.etat} onChange={(e) => setForm({ ...form, etat: e.target.value })}>
              {ETATS_ACTION.map((et) => <option key={et} value={et}>{libelle(et)}</option>)}
            </Select>
          </Field>
          <Field label="Date cible">
            <Input type="date" value={form.date_cible} onChange={(e) => setForm({ ...form, date_cible: e.target.value })} />
          </Field>
        </div>
        <Field label={`Avancement : ${form.avancement} %`}>
          <input type="range" min={0} max={100} value={form.avancement} onChange={(e) => setForm({ ...form, avancement: Number(e.target.value) })} className="w-full" />
        </Field>
        <Field label="SI concernés (mutualisation possible)">
          <div className="flex flex-wrap gap-3 rounded-md border border-border p-2">
            {sis.map((s) => (
              <label key={s.id} className="flex items-center gap-1.5 text-sm">
                <input
                  type="checkbox"
                  checked={form.si_ids.includes(s.id)}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      si_ids: e.target.checked ? [...form.si_ids, s.id] : form.si_ids.filter((i) => i !== s.id),
                    })
                  }
                />
                {s.nom}
              </label>
            ))}
          </div>
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Enregistrer</Button>
        </div>
      </form>
    </Modal>
  );
}
