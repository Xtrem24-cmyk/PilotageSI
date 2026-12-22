import { Fragment, useCallback, useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/lib/api";
import type { BudgetLigne, DocumentProjet, Projet, Tache, TacheCommentaire, UtilisateurAffectable } from "@/lib/types";
import { Badge, Button, Card, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import { PRIORITES, STATUTS_PROJET, dateFr, euros, libelle } from "@/lib/format";
import { useSis } from "@/hooks/useSis";
import Gantt from "@/components/Gantt";

export default function ProjetDetail({
  projetId: projetIdProp,
  retour,
  children,
}: {
  /** Identifiant du projet — sinon lu depuis l'URL (/projets/:id) */
  projetId?: number;
  /** Lien de retour personnalisé (défaut : ← Retour au portefeuille) */
  retour?: { to: string; label: string };
  /** Sections additionnelles affichées après les cartes (ex. source BlueKango) */
  children?: ReactNode;
} = {}) {
  const { id } = useParams();
  const projetId = projetIdProp ?? Number(id);
  const { siActif } = useSis();
  const [projet, setProjet] = useState<Projet | null>(null);
  const [taches, setTaches] = useState<Tache[] | null>(null);
  const [budget, setBudget] = useState<BudgetLigne[]>([]);
  const [documents, setDocuments] = useState<DocumentProjet[]>([]);
  const [affectables, setAffectables] = useState<UtilisateurAffectable[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [editionTache, setEditionTache] = useState<Tache | null>(null);
  const [parentSousEtape, setParentSousEtape] = useState<Tache | null>(null);
  const [nouvelleTache, setNouvelleTache] = useState(false);
  const [commentairesTache, setCommentairesTache] = useState<Tache | null>(null);
  const [ligneBudgetOuverte, setLigneBudgetOuverte] = useState(false);
  const [editionProjet, setEditionProjet] = useState(false);
  const [uploadDoc, setUploadDoc] = useState<{ open: boolean; ligne: BudgetLigne | null }>({ open: false, ligne: null });

  const charger = useCallback(() => {
    setErreur(null);
    Promise.all([
      api.get<Projet>(`/projets/${projetId}`),
      api.get<Tache[]>(`/projets/${projetId}/taches`),
      api.get<BudgetLigne[]>(`/projets/${projetId}/budget`),
      api.get<DocumentProjet[]>(`/projets/${projetId}/documents`),
      api.get<UtilisateurAffectable[]>("/projets/utilisateurs-affectables"),
    ])
      .then(([p, t, b, d, a]) => {
        setProjet(p);
        setTaches(t);
        setBudget(b);
        setDocuments(d);
        setAffectables(a);
      })
      .catch((e) => setErreur(e instanceof Error ? e.message : "Erreur de chargement"));
  }, [projetId]);

  useEffect(charger, [charger, siActif]);

  if (erreur) return <ErrorBanner message={erreur} />;
  if (!projet || !taches) return <Spinner />;

  const chargePrevueTotale = taches.reduce((s, t) => s + (t.charge_prevue ?? 0), 0);
  const chargeReelleTotale = taches.reduce((s, t) => s + (t.charge_reelle ?? 0), 0);
  const budgetPrevu = budget.reduce((s, b) => s + b.montant_prevu, 0) || projet.budget_prevu;
  const budgetEngage = budget.reduce((s, b) => s + b.montant_engage, 0) || projet.budget_engage;
  const prevuInvestissement = budget.filter((b) => b.nature === "investissement").reduce((s, b) => s + b.montant_prevu, 0);
  const prevuExploitation = budget.filter((b) => b.nature === "exploitation").reduce((s, b) => s + b.montant_prevu, 0);
  const budgetTri = [...budget].sort((a, b) => (a.annee ?? 0) - (b.annee ?? 0) || a.libelle.localeCompare(b.libelle));

  const racines = taches.filter((t) => !t.parent_id);
  const enfantsDe = (parentId: number) => taches.filter((t) => t.parent_id === parentId);

  async function changerStatut(statut: string) {
    if (!projet || statut === projet.statut) return;
    try {
      const p = await api.patch<Projet>(`/projets/${projetId}`, { statut });
      setProjet(p);
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function supprimerTache(t: Tache) {
    if (!window.confirm(`Supprimer la tâche « ${t.libelle} » ?`)) return;
    try {
      await api.del(`/projets/taches/${t.id}`);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function supprimerLigneBudget(b: BudgetLigne) {
    if (!window.confirm(`Supprimer la ligne budgétaire « ${b.libelle} » ?`)) return;
    try {
      await api.del(`/projets/${projetId}/budget/${b.id}`);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  function ligneTache(t: Tache, niveau: number) {
    return (
      <tr key={t.id} className="border-b border-slate-100 align-top">
        <td className="px-2 py-2" style={{ paddingLeft: `${8 + niveau * 24}px` }}>
          {t.est_jalon && <span className="mr-1 text-amber-500">◆</span>}
          <button className="font-medium text-primary hover:underline" onClick={() => setEditionTache(t)}>{t.libelle}</button>
          {t.affecte_a_nom && (
            <Badge className="ml-2 bg-indigo-100 text-indigo-800">👤 {t.affecte_a_nom}</Badge>
          )}
          <div className="mt-1 flex flex-wrap items-center gap-1">
            <Button size="sm" variant="ghost" onClick={() => setParentSousEtape(t)}>+ Sous-étape</Button>
            <Button size="sm" variant="ghost" onClick={() => setCommentairesTache(t)}>💬 Commentaires</Button>
          </div>
        </td>
        <td className="px-2 py-2">{dateFr(t.date_debut)}</td>
        <td className="px-2 py-2">{dateFr(t.date_fin)}</td>
        <td className="px-2 py-2">{t.charge_prevue}</td>
        <td className="px-2 py-2">{t.charge_reelle}</td>
        <td className="px-2 py-2">
          <div className="flex items-center gap-2">
            <div className="h-1.5 w-16 overflow-hidden rounded bg-slate-200">
              <div className="h-full bg-primary" style={{ width: `${t.avancement}%` }} />
            </div>
            <span className="text-2xs">{t.avancement} %</span>
          </div>
        </td>
        <td className="px-2 py-2 text-right">
          <Button size="sm" variant="ghost" onClick={() => supprimerTache(t)}>✕</Button>
        </td>
      </tr>
    );
  }

  return (
    <div>
      <PageHeader
        title={projet.nom}
        subtitle={`${projet.code ?? ""} · ${dateFr(projet.date_debut)} → ${dateFr(projet.date_fin)}`}
        actions={
          <div className="flex items-center gap-3">
            <Button size="sm" variant="secondary" onClick={() => setEditionProjet(true)}>✎ Modifier</Button>
            <Link to={retour?.to ?? "/projets"} className="text-sm text-primary hover:underline">
              ← {retour?.label ?? "Retour au portefeuille"}
            </Link>
          </div>
        }
      />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Statut</div>
          <Select className="mt-1 w-full text-sm" value={projet.statut} onChange={(e) => changerStatut(e.target.value)}>
            {STATUTS_PROJET.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
          </Select>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Avancement</div>
          <div className="kpi-value">{projet.avancement} %</div>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Budget prévu / engagé</div>
          <div className="text-sm font-semibold">{euros(budgetPrevu)} / {euros(budgetEngage)}</div>
          {(prevuInvestissement > 0 || prevuExploitation > 0) && (
            <div className="mt-1 text-2xs text-slate-500">
              Inv. {euros(prevuInvestissement)} · Exp. {euros(prevuExploitation)}
            </div>
          )}
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Charge prévue</div>
          <div className="kpi-value">{chargePrevueTotale} j</div>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Charge réalisée</div>
          <div className="kpi-value">{chargeReelleTotale} j</div>
        </div>
      </div>

      {projet.description && <p className="mt-4 text-sm text-slate-600">{projet.description}</p>}

      <div className="mt-6 grid grid-cols-1 gap-4">
        <Card title="Diagramme de Gantt">
          <Gantt taches={taches} onSelection={(t) => setEditionTache(t)} />
        </Card>

        <Card
          title="Tâches, jalons, sous-étapes et charges"
          actions={<Button size="sm" onClick={() => { setParentSousEtape(null); setEditionTache(null); setNouvelleTache(true); }}>+ Nouvelle tâche</Button>}
        >
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase text-slate-500">
                  <th className="px-2 py-2">Tâche</th>
                  <th className="px-2 py-2">Début</th>
                  <th className="px-2 py-2">Fin</th>
                  <th className="px-2 py-2">Prévue (j)</th>
                  <th className="px-2 py-2">Réelle (j)</th>
                  <th className="px-2 py-2">Avancement</th>
                  <th className="px-2 py-2"></th>
                </tr>
              </thead>
              <tbody>
                {racines.length === 0 && (
                  <tr><td colSpan={7} className="py-6 text-center text-slate-400">Aucune tâche</td></tr>
                )}
                {racines.map((t) => (
                  <Fragment key={t.id}>
                    {ligneTache(t, 0)}
                    {enfantsDe(t.id).map((s) => ligneTache(s, 1))}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card
          title="Budget détaillé"
          actions={<Button size="sm" onClick={() => setLigneBudgetOuverte(true)}>+ Ajouter une ligne</Button>}
        >
          {budget.length === 0 ? (
            <p className="text-sm text-slate-400">Aucune ligne budgétaire. Les montants saisis sur le projet sont utilisés.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase text-slate-500">
                  <th className="px-2 py-2">Ligne</th>
                  <th className="px-2 py-2">Exercice</th>
                  <th className="px-2 py-2">Nature</th>
                  <th className="px-2 py-2">Prévu</th>
                  <th className="px-2 py-2">Engagé</th>
                  <th className="px-2 py-2">Réalisé</th>
                  <th className="px-2 py-2"></th>
                </tr>
              </thead>
              <tbody>
                {budgetTri.map((b) => (
                  <tr key={b.id} className="border-b border-slate-100">
                    <td className="px-2 py-2">{b.libelle}</td>
                    <td className="px-2 py-2">{b.annee ?? "—"}</td>
                    <td className="px-2 py-2">
                      <Badge className={b.nature === "investissement" ? "bg-indigo-100 text-indigo-800" : "bg-emerald-100 text-emerald-800"}>
                        {b.nature === "investissement" ? "Investissement" : "Exploitation"}
                      </Badge>
                    </td>
                    <td className="px-2 py-2">{euros(b.montant_prevu)}</td>
                    <td className="px-2 py-2">{euros(b.montant_engage)}</td>
                    <td className="px-2 py-2">{euros(b.montant_realise)}</td>
                    <td className="px-2 py-2 text-right">
                      <Button size="sm" variant="ghost" title="Pièce jointe (intégrée à la GED)" onClick={() => setUploadDoc({ open: true, ligne: b })}>📎</Button>
                      <Button size="sm" variant="ghost" title="Supprimer la ligne" onClick={() => supprimerLigneBudget(b)}>✕</Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card
          title="Documents du projet (GED)"
          actions={<Button size="sm" onClick={() => setUploadDoc({ open: true, ligne: null })}>+ Joindre un document</Button>}
        >
          {documents.length === 0 ? (
            <p className="text-sm text-slate-400">
              Aucun document. Les pièces jointes du projet et des lignes budgétaires sont intégrées automatiquement à la GED.
            </p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase text-slate-500">
                  <th className="px-2 py-2">Document</th>
                  <th className="px-2 py-2">Statut</th>
                  <th className="px-2 py-2">Version</th>
                  <th className="px-2 py-2"></th>
                </tr>
              </thead>
              <tbody>
                {documents.map((d) => (
                  <tr key={d.id} className="border-b border-slate-100">
                    <td className="px-2 py-2">
                      <div className="font-medium">{d.titre}</div>
                      {d.description && <div className="text-xs text-slate-500">{d.description}</div>}
                    </td>
                    <td className="px-2 py-2"><Badge className="bg-slate-100 text-slate-700">{libelle(d.statut)}</Badge></td>
                    <td className="px-2 py-2">v{d.version_courante}</td>
                    <td className="px-2 py-2 text-right">
                      <Link to="/ged" className="text-xs text-primary hover:underline">Voir dans la GED</Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      {children}

      <FormulaireTache
        open={parentSousEtape != null || editionTache != null || nouvelleTache}
        projetId={projetId}
        tache={editionTache}
        parent={parentSousEtape}
        affectables={affectables}
        taches={taches}
        onClose={() => { setEditionTache(null); setParentSousEtape(null); setNouvelleTache(false); }}
        onEnregistre={charger}
      />

      <FormulaireLigneBudget
        open={ligneBudgetOuverte}
        projetId={projetId}
        onClose={() => setLigneBudgetOuverte(false)}
        onEnregistre={charger}
      />

      <FormulaireDocument
        open={uploadDoc.open}
        projetId={projetId}
        ligne={uploadDoc.ligne}
        onClose={() => setUploadDoc({ open: false, ligne: null })}
        onEnregistre={charger}
      />

      <CommentairesTache
        open={commentairesTache != null}
        tache={commentairesTache}
        onClose={() => setCommentairesTache(null)}
      />

      <FormulaireEditerProjet
        open={editionProjet}
        projet={projet}
        onClose={() => setEditionProjet(false)}
        onEnregistre={charger}
      />
    </div>
  );
}

function FormulaireEditerProjet({ open, projet, onClose, onEnregistre }: {
  open: boolean;
  projet: Projet;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const { sis } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    nom: "", description: "", date_debut: "", date_fin: "", budget_prevu: 0,
    priorite: "moyenne", statut: "en_cours", si_ids: [] as number[],
  });

  useEffect(() => {
    if (open && projet) {
      setForm({
        nom: projet.nom,
        description: projet.description ?? "",
        date_debut: projet.date_debut ?? "",
        date_fin: projet.date_fin ?? "",
        budget_prevu: projet.budget_prevu,
        priorite: projet.priorite,
        statut: projet.statut,
        si_ids: projet.si_ids ?? [],
      });
      setErreur(null);
    }
  }, [open, projet]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      await api.patch(`/projets/${projet.id}`, {
        ...form,
        description: form.description || null,
        date_debut: form.date_debut || null,
        date_fin: form.date_fin || null,
      });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Modifier le projet" onClose={onClose}>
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
        <p className="text-2xs text-slate-400">Un projet n'est pas supprimable : pour l'abandonner, utilisez le statut « annulé ».</p>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Enregistrer</Button>
        </div>
      </form>
    </Modal>
  );
}

function FormulaireTache({ open, projetId, tache, parent, affectables, taches, onClose, onEnregistre }: {
  open: boolean;
  projetId: number;
  tache: Tache | null;
  parent: Tache | null;
  affectables: UtilisateurAffectable[];
  taches: Tache[];
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    libelle: "", description: "", date_debut: "", date_fin: "",
    charge_prevue: 0, charge_reelle: 0, avancement: 0, est_jalon: false,
    affecte_a_id: "" as string,
    parent_id: "" as string,
  });

  useEffect(() => {
    const parentId = tache?.parent_id ?? parent?.id ?? null;
    if (tache) {
      setForm({
        libelle: tache.libelle,
        description: tache.description ?? "",
        date_debut: tache.date_debut ?? "",
        date_fin: tache.date_fin ?? "",
        charge_prevue: tache.charge_prevue,
        charge_reelle: tache.charge_reelle,
        avancement: tache.avancement,
        est_jalon: tache.est_jalon,
        affecte_a_id: tache.affecte_a_id ? String(tache.affecte_a_id) : "",
        parent_id: parentId != null ? String(parentId) : "",
      });
    } else {
      setForm({ libelle: "", description: "", date_debut: "", date_fin: "", charge_prevue: 0, charge_reelle: 0, avancement: 0, est_jalon: false, affecte_a_id: "", parent_id: parentId != null ? String(parentId) : "" });
    }
    setErreur(null);
  }, [tache, parent, open]);

  // Choix possibles de tâche parente : toutes sauf la tâche elle-même et ses descendantes
  const parentsPossibles = (() => {
    if (!tache) return taches;
    const descendants = new Set<number>([tache.id]);
    let evolution = true;
    while (evolution) {
      evolution = false;
      for (const t of taches) {
        if (t.parent_id != null && descendants.has(t.parent_id) && !descendants.has(t.id)) {
          descendants.add(t.id);
          evolution = true;
        }
      }
    }
    return taches.filter((t) => !descendants.has(t.id));
  })();

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    const payload = {
      ...form,
      projet_id: projetId,
      parent_id: form.parent_id ? Number(form.parent_id) : null,
      affecte_a_id: form.affecte_a_id ? Number(form.affecte_a_id) : null,
      description: form.description || null,
      date_debut: form.date_debut || null,
      date_fin: form.date_fin || null,
    };
    try {
      if (tache) await api.patch(`/projets/taches/${tache.id}`, payload);
      else await api.post(`/projets/${projetId}/taches`, payload);
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={tache ? `Modifier « ${tache.libelle} »` : parent ? `Nouvelle sous-étape de « ${parent.libelle} »` : "Nouvelle tâche"} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Libellé">
          <Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required maxLength={200} />
        </Field>
        <Field label="Description">
          <Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <Field label="Tâche parente">
          <Select value={form.parent_id} onChange={(e) => setForm({ ...form, parent_id: e.target.value })}>
            <option value="">— Tâche de premier niveau —</option>
            {parentsPossibles.map((t) => (
              <option key={t.id} value={t.id}>{t.libelle}</option>
            ))}
          </Select>
        </Field>
        <Field label="Affectée à">
          <Select value={form.affecte_a_id} onChange={(e) => setForm({ ...form, affecte_a_id: e.target.value })}>
            <option value="">— Non affectée —</option>
            {affectables.map((u) => (
              <option key={u.id} value={u.id}>{u.nom_complet} ({u.email})</option>
            ))}
          </Select>
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Début"><Input type="date" value={form.date_debut} onChange={(e) => setForm({ ...form, date_debut: e.target.value })} /></Field>
          <Field label={form.est_jalon ? "Date du jalon" : "Fin"}><Input type="date" value={form.date_fin} onChange={(e) => setForm({ ...form, date_fin: e.target.value })} /></Field>
          <Field label="Charge prévue (j)"><Input type="number" min={0} step={0.5} value={form.charge_prevue} onChange={(e) => setForm({ ...form, charge_prevue: Number(e.target.value) })} /></Field>
          <Field label="Charge réelle (j)"><Input type="number" min={0} step={0.5} value={form.charge_reelle} onChange={(e) => setForm({ ...form, charge_reelle: Number(e.target.value) })} /></Field>
        </div>
        <Field label={`Avancement : ${form.avancement} %`}>
          {tache && taches.some((t) => t.parent_id === tache.id) ? (
            <div>
              <input type="range" min={0} max={100} value={form.avancement} disabled className="w-full opacity-50" />
              <p className="mt-1 text-2xs text-slate-400">
                Avancement dérivé automatiquement de la moyenne des sous-étapes —
                modifiez l'avancement des sous-étapes ci-dessous dans la liste.
              </p>
            </div>
          ) : (
            <input type="range" min={0} max={100} value={form.avancement} onChange={(e) => setForm({ ...form, avancement: Number(e.target.value) })} className="w-full" />
          )}
        </Field>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={form.est_jalon} onChange={(e) => setForm({ ...form, est_jalon: e.target.checked })} />
          Jalon (étape clé sans durée)
        </label>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Enregistrer</Button>
        </div>
      </form>
    </Modal>
  );
}

function FormulaireLigneBudget({ open, projetId, onClose, onEnregistre }: {
  open: boolean;
  projetId: number;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ libelle: "", annee: new Date().getFullYear(), nature: "investissement", montant_prevu: 0, montant_engage: 0, montant_realise: 0 });

  useEffect(() => {
    if (open) {
      setForm({ libelle: "", annee: new Date().getFullYear(), nature: "investissement", montant_prevu: 0, montant_engage: 0, montant_realise: 0 });
      setErreur(null);
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      await api.post(`/projets/${projetId}/budget`, { ...form, annee: form.annee || null });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Nouvelle ligne budgétaire" onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Libellé">
          <Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required maxLength={200} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Exercice"><Input type="number" min={2000} max={2100} value={form.annee} onChange={(e) => setForm({ ...form, annee: Number(e.target.value) })} /></Field>
          <Field label="Nature">
            <Select value={form.nature} onChange={(e) => setForm({ ...form, nature: e.target.value })}>
              <option value="investissement">Investissement</option>
              <option value="exploitation">Exploitation</option>
            </Select>
          </Field>
          <Field label="Montant prévu (€)"><Input type="number" min={0} step={0.01} value={form.montant_prevu} onChange={(e) => setForm({ ...form, montant_prevu: Number(e.target.value) })} /></Field>
          <Field label="Montant engagé (€)"><Input type="number" min={0} step={0.01} value={form.montant_engage} onChange={(e) => setForm({ ...form, montant_engage: Number(e.target.value) })} /></Field>
          <Field label="Montant réalisé (€)"><Input type="number" min={0} step={0.01} value={form.montant_realise} onChange={(e) => setForm({ ...form, montant_realise: Number(e.target.value) })} /></Field>
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Ajouter</Button>
        </div>
      </form>
    </Modal>
  );
}

function FormulaireDocument({ open, projetId, ligne, onClose, onEnregistre }: {
  open: boolean;
  projetId: number;
  ligne: BudgetLigne | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [libelleDoc, setLibelleDoc] = useState("");
  const [fichier, setFichier] = useState<File | null>(null);
  const [envoi, setEnvoi] = useState(false);

  useEffect(() => {
    if (open) {
      setLibelleDoc("");
      setFichier(null);
      setErreur(null);
      setEnvoi(false);
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    if (!fichier) {
      setErreur("Sélectionnez un fichier");
      return;
    }
    setErreur(null);
    setEnvoi(true);
    const params = new URLSearchParams();
    if (libelleDoc.trim()) params.set("libelle", libelleDoc.trim());
    if (ligne) params.set("budget_ligne_id", String(ligne.id));
    const data = new FormData();
    data.append("fichier", fichier);
    try {
      await api.post(`/projets/${projetId}/documents${params.toString() ? `?${params}` : ""}`, data, true);
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur d'envoi");
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <Modal open={open} title={ligne ? `Pièce jointe — ligne « ${ligne.libelle} »` : "Joindre un document au projet"} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Fichier">
          <Input type="file" onChange={(e) => setFichier(e.target.files?.[0] ?? null)} required />
        </Field>
        <Field label="Libellé (optionnel — sinon nom du fichier)">
          <Input value={libelleDoc} onChange={(e) => setLibelleDoc(e.target.value)} maxLength={300} />
        </Field>
        <p className="text-xs text-slate-500">
          Le fichier est intégré à la GED (catégorie « Projets »), chiffré et versionné.
          {ligne && " Il sera rattaché à la ligne budgétaire sélectionnée."}
        </p>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit" disabled={envoi}>{envoi ? "Envoi…" : "Joindre"}</Button>
        </div>
      </form>
    </Modal>
  );
}

function CommentairesTache({ open, tache, onClose }: {
  open: boolean;
  tache: Tache | null;
  onClose: () => void;
}) {
  const [commentaires, setCommentaires] = useState<TacheCommentaire[] | null>(null);
  const [contenu, setContenu] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);

  const chargerCommentaires = useCallback(() => {
    if (!tache) return;
    api.get<TacheCommentaire[]>(`/projets/taches/${tache.id}/commentaires`)
      .then((c) => setCommentaires(c))
      .catch((e) => setErreur(e instanceof Error ? e.message : "Erreur"));
  }, [tache]);

  useEffect(() => {
    if (open && tache) {
      setCommentaires(null);
      setContenu("");
      setErreur(null);
      chargerCommentaires();
    }
  }, [open, tache, chargerCommentaires]);

  async function ajouter(e: FormEvent) {
    e.preventDefault();
    if (!tache || !contenu.trim()) return;
    setErreur(null);
    try {
      await api.post(`/projets/taches/${tache.id}/commentaires`, { contenu: contenu.trim() });
      setContenu("");
      chargerCommentaires();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function supprimer(c: TacheCommentaire) {
    if (!tache || !window.confirm("Supprimer ce commentaire ?")) return;
    try {
      await api.del(`/projets/taches/${tache.id}/commentaires/${c.id}`);
      chargerCommentaires();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={tache ? `Commentaires — « ${tache.libelle} »` : "Commentaires"} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <div className="max-h-64 space-y-2 overflow-y-auto">
        {commentaires === null && <Spinner label="Chargement des commentaires…" />}
        {commentaires?.length === 0 && <p className="text-sm text-slate-400">Aucun commentaire pour l'instant.</p>}
        {commentaires?.map((c) => (
          <div key={c.id} className="rounded border border-border p-2">
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>{c.auteur_nom ?? "Utilisateur"} · {dateFr(c.cree_le)}</span>
              <Button size="sm" variant="ghost" onClick={() => supprimer(c)}>✕</Button>
            </div>
            <p className="mt-1 whitespace-pre-wrap text-sm">{c.contenu}</p>
          </div>
        ))}
      </div>
      <form onSubmit={ajouter} className="mt-3 space-y-2">
        <Textarea
          rows={2}
          placeholder="Ajouter un commentaire…"
          value={contenu}
          onChange={(e) => setContenu(e.target.value)}
        />
        <div className="flex justify-end">
          <Button type="submit" disabled={!contenu.trim()}>Publier</Button>
        </div>
      </form>
    </Modal>
  );
}
