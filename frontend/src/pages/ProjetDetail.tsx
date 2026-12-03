import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/lib/api";
import type { BudgetLigne, Projet, Tache } from "@/lib/types";
import { Badge, Button, Card, ErrorBanner, Field, Input, Modal, PageHeader, Spinner, Textarea } from "@/components/ui";
import { dateFr, euros, libelle } from "@/lib/format";
import { useSis } from "@/hooks/useSis";
import Gantt from "@/components/Gantt";

export default function ProjetDetail() {
  const { id } = useParams();
  const projetId = Number(id);
  const { siActif } = useSis();
  const [projet, setProjet] = useState<Projet | null>(null);
  const [taches, setTaches] = useState<Tache[] | null>(null);
  const [budget, setBudget] = useState<BudgetLigne[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [editionTache, setEditionTache] = useState<Tache | null>(null);
  const [nouvelleTache, setNouvelleTache] = useState(false);

  const charger = useCallback(() => {
    setErreur(null);
    Promise.all([
      api.get<Projet>(`/projets/${projetId}`),
      api.get<Tache[]>(`/projets/${projetId}/taches`),
      api.get<BudgetLigne[]>(`/projets/${projetId}/budget`),
    ])
      .then(([p, t, b]) => {
        setProjet(p);
        setTaches(t);
        setBudget(b);
      })
      .catch((e) => setErreur(e.message));
  }, [projetId]);

  useEffect(charger, [charger, siActif]);

  if (erreur) return <ErrorBanner message={erreur} />;
  if (!projet || !taches) return <Spinner />;

  const chargePrevueTotale = taches.reduce((s, t) => s + (t.charge_prevue ?? 0), 0);
  const chargeReelleTotale = taches.reduce((s, t) => s + (t.charge_reelle ?? 0), 0);
  const budgetPrevu = budget.reduce((s, b) => s + b.montant_prevu, 0) || projet.budget_prevu;
  const budgetEngage = budget.reduce((s, b) => s + b.montant_engage, 0) || projet.budget_engage;

  async function supprimerTache(t: Tache) {
    if (!window.confirm(`Supprimer la tâche « ${t.libelle} » ?`)) return;
    try {
      await api.del(`/projets/taches/${t.id}`);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  return (
    <div>
      <PageHeader
        title={projet.nom}
        subtitle={`${projet.code ?? ""} · ${dateFr(projet.date_debut)} → ${dateFr(projet.date_fin)}`}
        actions={<Link to="/projets" className="text-sm text-primary hover:underline">← Retour au portefeuille</Link>}
      />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Statut</div>
          <Badge className="mt-1 bg-blue-100 text-blue-800">{libelle(projet.statut)}</Badge>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Avancement</div>
          <div className="kpi-value">{projet.avancement} %</div>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Budget prévu / engagé</div>
          <div className="text-sm font-semibold">{euros(budgetPrevu)} / {euros(budgetEngage)}</div>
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
          title="Tâches, jalons et charges"
          actions={<Button size="sm" onClick={() => setNouvelleTache(true)}>+ Nouvelle tâche</Button>}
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
                {taches.length === 0 && (
                  <tr><td colSpan={7} className="py-6 text-center text-slate-400">Aucune tâche</td></tr>
                )}
                {taches.map((t) => (
                  <tr key={t.id} className="border-b border-slate-100">
                    <td className="px-2 py-2">
                      {t.est_jalon && <span className="mr-1 text-amber-500">◆</span>}
                      <button className="font-medium text-primary hover:underline" onClick={() => setEditionTache(t)}>{t.libelle}</button>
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
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Budget détaillé">
          {budget.length === 0 ? (
            <p className="text-sm text-slate-400">Aucune ligne budgétaire. Les montants saisis sur le projet sont utilisés.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase text-slate-500">
                  <th className="px-2 py-2">Ligne</th>
                  <th className="px-2 py-2">Année</th>
                  <th className="px-2 py-2">Prévu</th>
                  <th className="px-2 py-2">Engagé</th>
                  <th className="px-2 py-2">Réalisé</th>
                </tr>
              </thead>
              <tbody>
                {budget.map((b) => (
                  <tr key={b.id} className="border-b border-slate-100">
                    <td className="px-2 py-2">{b.libelle}</td>
                    <td className="px-2 py-2">{b.annee ?? "—"}</td>
                    <td className="px-2 py-2">{euros(b.montant_prevu)}</td>
                    <td className="px-2 py-2">{euros(b.montant_engage)}</td>
                    <td className="px-2 py-2">{euros(b.montant_realise)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      <FormulaireTache
        open={nouvelleTache || editionTache != null}
        projetId={projetId}
        tache={editionTache}
        onClose={() => { setNouvelleTache(false); setEditionTache(null); }}
        onEnregistre={charger}
      />
    </div>
  );
}

function FormulaireTache({ open, projetId, tache, onClose, onEnregistre }: {
  open: boolean;
  projetId: number;
  tache: Tache | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    libelle: "", description: "", date_debut: "", date_fin: "",
    charge_prevue: 0, charge_reelle: 0, avancement: 0, est_jalon: false,
  });

  useEffect(() => {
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
      });
    } else {
      setForm({ libelle: "", description: "", date_debut: "", date_fin: "", charge_prevue: 0, charge_reelle: 0, avancement: 0, est_jalon: false });
    }
    setErreur(null);
  }, [tache, open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    const payload = {
      ...form,
      projet_id: projetId,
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
    <Modal open={open} title={tache ? `Modifier « ${tache.libelle} »` : "Nouvelle tâche"} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Libellé">
          <Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required maxLength={200} />
        </Field>
        <Field label="Description">
          <Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Début"><Input type="date" value={form.date_debut} onChange={(e) => setForm({ ...form, date_debut: e.target.value })} /></Field>
          <Field label={form.est_jalon ? "Date du jalon" : "Fin"}><Input type="date" value={form.date_fin} onChange={(e) => setForm({ ...form, date_fin: e.target.value })} /></Field>
          <Field label="Charge prévue (j)"><Input type="number" min={0} step={0.5} value={form.charge_prevue} onChange={(e) => setForm({ ...form, charge_prevue: Number(e.target.value) })} /></Field>
          <Field label="Charge réelle (j)"><Input type="number" min={0} step={0.5} value={form.charge_reelle} onChange={(e) => setForm({ ...form, charge_reelle: Number(e.target.value) })} /></Field>
        </div>
        <Field label={`Avancement : ${form.avancement} %`}>
          <input type="range" min={0} max={100} value={form.avancement} onChange={(e) => setForm({ ...form, avancement: Number(e.target.value) })} className="w-full" />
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
