import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, downloadFile } from "@/lib/api";
import type { Action, Preuve } from "@/lib/types";
import { Badge, Button, Card, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import { ETATS_ACTION, PRIORITES, dateFr, libelle, octets } from "@/lib/format";
import { useSis } from "@/hooks/useSis";
import ProjetDetail from "@/pages/ProjetDetail";

const COULEUR_ETAT: Record<string, string> = {
  a_faire: "bg-slate-200 text-slate-700",
  en_cours: "bg-blue-100 text-blue-800",
  bloquee: "bg-amber-100 text-amber-800",
  terminee: "bg-green-100 text-green-800",
  abandonnee: "bg-slate-100 text-slate-500",
};

const COULEUR_PRIORITE: Record<string, string> = {
  basse: "bg-slate-100 text-slate-600",
  moyenne: "bg-blue-100 text-blue-800",
  haute: "bg-orange-100 text-orange-800",
  critique: "bg-red-100 text-red-800",
};

/** Fiche de traitement d'une action BlueKango — même fonctionnement que la
 * fiche projet : page dédiée, modification en ligne et par modal, preuves/pièces
 * jointes intégrées à la GED, métadonnées de source BlueKango. */
export default function ActionDetail() {
  const { id } = useParams();
  const actionId = Number(id);
  const { siActif } = useSis();
  const [action, setAction] = useState<Action | null>(null);
  const [preuves, setPreuves] = useState<Preuve[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [edition, setEdition] = useState(false);
  const [preuveOuverte, setPreuveOuverte] = useState(false);
  const [creationProjet, setCreationProjet] = useState(false);

  const charger = useCallback(() => {
    setErreur(null);
    Promise.all([
      api.get<Action>(`/actions/${actionId}`),
      api.get<Preuve[]>(`/preuves?objet_type=action&objet_id=${actionId}`),
    ])
      .then(([a, p]) => {
        setAction(a);
        setPreuves(p);
      })
      .catch((e) => setErreur(e instanceof Error ? e.message : "Erreur de chargement"));
  }, [actionId]);

  useEffect(charger, [charger, siActif]);

  if (erreur) return <ErrorBanner message={erreur} />;
  if (!action) return <Spinner />;

  // L'action est adossée à un projet (tâches / budget / Gantt / documents) : la
  // fiche délègue à la page projet, avec les cartes BlueKango en sections
  // additionnelles. Même fonctionnement que la fiche d'un projet manuel.
  if (action.projet_id) {
    return (
      <ProjetDetail
        projetId={action.projet_id}
        retour={{ to: "/bluekango", label: "Retour à la rubrique BlueKango" }}
      >
        <div className="mt-6 grid grid-cols-1 gap-4">
          <CartePreuves preuves={preuves} onAjouter={() => setPreuveOuverte(true)} onSupprimer={supprimerPreuve} />
          <Card title="Source BlueKango">
            <BlocSourceBK action={action} />
          </Card>
        </div>
        <ModalEdition
          open={edition}
          action={action}
          onClose={() => setEdition(false)}
          onEnregistre={charger}
        />
        <FormulairePreuve
          open={preuveOuverte}
          objetId={actionId}
          siId={siActif}
          onClose={() => setPreuveOuverte(false)}
          onEnregistre={charger}
        />
      </ProjetDetail>
    );
  }

  async function creerProjetLie() {
    setCreationProjet(true);
    setErreur(null);
    try {
      await api.post<Action>(`/actions/${actionId}/projet-lie`);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    } finally {
      setCreationProjet(false);
    }
  }

  async function patch(champs: Partial<Action>) {
    try {
      const a = await api.patch<Action>(`/actions/${actionId}`, champs);
      setAction(a);
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function supprimerPreuve(p: Preuve) {
    if (!window.confirm(`Supprimer la preuve « ${p.nom} » ?`)) return;
    try {
      await api.del(`/preuves/${p.id}`);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  return (
    <div>
      <PageHeader
        title={action.libelle}
        subtitle={`${action.reference ?? ""} · Origine BlueKango · Échéance : ${dateFr(action.date_cible)}`}
        actions={
          <div className="flex items-center gap-3">
            <Button size="sm" variant="secondary" onClick={() => setEdition(true)}>✎ Modifier</Button>
            <Link to="/bluekango" className="text-sm text-primary hover:underline">← Retour à la rubrique</Link>
          </div>
        }
      />
      <ErrorBanner message={erreur} />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">État</div>
          <Select className="mt-1 w-full text-sm" value={action.etat} onChange={(e) => patch({ etat: e.target.value, avancement: e.target.value === "terminee" ? 100 : action.avancement })}>
            {ETATS_ACTION.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
          </Select>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Priorité</div>
          <Select className="mt-1 w-full text-sm" value={action.priorite} onChange={(e) => patch({ priorite: e.target.value })}>
            {PRIORITES.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
          </Select>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Avancement</div>
          <input
            type="range" min={0} max={100} step={5} value={action.avancement}
            onChange={(e) => patch({ avancement: Number(e.target.value) })}
            className="mt-2 w-full"
          />
          <div className="kpi-value">{action.avancement} %</div>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Échéance</div>
          <Input type="date" className="mt-1 w-full text-sm" value={action.date_cible ?? ""} onChange={(e) => patch({ date_cible: e.target.value || null })} />
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Responsable</div>
          <div className="mt-1 text-sm font-semibold">{action.responsable_nom ?? "—"}</div>
          {action.responsable_nom && (
            <div className="text-2xs text-slate-400">apparié depuis les pilotes BK</div>
          )}
        </div>
      </div>

      {action.description && <p className="mt-4 whitespace-pre-line text-sm text-slate-600">{action.description}</p>}

      <div className="mt-4 rounded-md border border-amber-200 bg-amber-50 px-4 py-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="text-sm text-amber-800">
            Cette action n'a pas encore de <strong>projet lié</strong> : créez-le pour bénéficier du même
            fonctionnement que la fiche projet (tâches, budget, Gantt, documents GED).
          </div>
          <Button size="sm" onClick={creerProjetLie} disabled={creationProjet}>
            {creationProjet ? "Création…" : "Créer le projet lié"}
          </Button>
        </div>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-4">
        <CartePreuves preuves={preuves} onAjouter={() => setPreuveOuverte(true)} onSupprimer={supprimerPreuve} />

        <Card title="Source BlueKango">
          <BlocSourceBK action={action} />
        </Card>
      </div>

      <ModalEdition
        open={edition}
        action={action}
        onClose={() => setEdition(false)}
        onEnregistre={charger}
      />
      <FormulairePreuve
        open={preuveOuverte}
        objetId={actionId}
        siId={siActif}
        onClose={() => setPreuveOuverte(false)}
        onEnregistre={charger}
      />
    </div>
  );
}

function CartePreuves({ preuves, onAjouter, onSupprimer }: {
  preuves: Preuve[];
  onAjouter: () => void;
  onSupprimer: (p: Preuve) => void;
}) {
  return (
    <Card
      title="Preuves et pièces jointes"
      actions={<Button size="sm" onClick={onAjouter}>📎 Ajouter une preuve / PJ</Button>}
    >
      {preuves.length === 0 ? (
        <p className="text-sm text-slate-400">Aucune preuve rattachée. Les fichiers ajoutés sont automatiquement intégrés à la GED (catégorie Preuves).</p>
      ) : (
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs uppercase text-slate-500">
              <th className="px-2 py-2">Preuve</th>
              <th className="px-2 py-2">Fichier</th>
              <th className="px-2 py-2">Obtenue le</th>
              <th className="px-2 py-2"></th>
            </tr>
          </thead>
          <tbody>
            {preuves.map((p) => (
              <tr key={p.id} className="border-b border-slate-100">
                <td className="px-2 py-2">
                  {p.nom}
                  {p.description && <div className="text-2xs text-slate-400">{p.description}</div>}
                </td>
                <td className="px-2 py-2 text-xs">
                  {p.nom_fichier ? (
                    <button className="text-primary hover:underline" onClick={() => downloadFile(`/preuves/${p.id}/telecharger`)}>
                      {p.nom_fichier} ({octets(p.taille_octets ?? 0)})
                    </button>
                  ) : "—"}
                </td>
                <td className="px-2 py-2">{dateFr(p.date_obtention)}</td>
                <td className="px-2 py-2 text-right">
                  <Button size="sm" variant="ghost" onClick={() => onSupprimer(p)}>✕</Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}

function ModalEdition({ open, action, onClose, onEnregistre }: {
  open: boolean;
  action: Action;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const { sis } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ libelle: "", description: "", priorite: "moyenne", date_cible: "", etat: "a_faire", avancement: 0, si_ids: [] as number[] });

  useEffect(() => {
    if (open && action) {
      setForm({
        libelle: action.libelle,
        description: action.description ?? "",
        priorite: action.priorite,
        date_cible: action.date_cible ?? "",
        etat: action.etat,
        avancement: action.avancement,
        si_ids: action.si_ids,
      });
      setErreur(null);
    }
  }, [open, action]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      await api.patch(`/actions/${action.id}`, {
        ...form,
        date_cible: form.date_cible || null,
        description: form.description || null,
      });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={`Modifier l'action ${action.reference ?? ""}`} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Intitulé de l'action">
          <Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required maxLength={300} />
        </Field>
        <Field label="Description">
          <Textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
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
          <Field label="Avancement (%)">
            <Input type="number" min={0} max={100} value={form.avancement} onChange={(e) => setForm({ ...form, avancement: Number(e.target.value) })} />
          </Field>
        </div>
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

function FormulairePreuve({ open, objetId, siId, onClose, onEnregistre }: {
  open: boolean;
  objetId: number;
  siId: number | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [nom, setNom] = useState("");
  const [description, setDescription] = useState("");
  const [dateObtention, setDateObtention] = useState("");
  const [fichier, setFichier] = useState<File | null>(null);
  const [envoi, setEnvoi] = useState(false);

  useEffect(() => {
    if (open) { setNom(""); setDescription(""); setDateObtention(""); setFichier(null); setErreur(null); setEnvoi(false); }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    setEnvoi(true);
    const params = new URLSearchParams({ nom, objet_type: "action", objet_id: String(objetId) });
    if (description.trim()) params.set("description", description.trim());
    if (dateObtention) params.set("date_obtention", dateObtention);
    const data = new FormData();
    if (fichier) data.append("fichier", fichier);
    try {
      const preuve = await api.post<Preuve>(`/preuves?${params.toString()}`, data, true);
      if (siId != null) await api.patch(`/preuves/${preuve.id}`, { si_ids: [siId] });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <Modal open={open} title="Nouvelle preuve / pièce jointe" onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Nom"><Input value={nom} onChange={(e) => setNom(e.target.value)} required maxLength={300} /></Field>
        <Field label="Description"><Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
        <Field label="Date d'obtention"><Input type="date" value={dateObtention} onChange={(e) => setDateObtention(e.target.value)} /></Field>
        <Field label="Fichier (optionnel — intégré automatiquement à la GED)">
          <Input type="file" onChange={(e) => setFichier(e.target.files?.[0] ?? null)} />
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit" disabled={envoi}>{envoi ? "Envoi…" : "Créer"}</Button>
        </div>
      </form>
    </Modal>
  );
}

/** Métadonnées brutes de la saisie BlueKango d'origine (lecture seule). */
export function BlocSourceBK({ action }: { action: Action }) {
  if (action.origine !== "bluekango" || !action.source_data) return null;
  let source: Record<string, unknown>;
  try {
    source = JSON.parse(action.source_data);
  } catch {
    return null;
  }

  // Dates BK : timestamp (secondes), jj/mm/aaaa ou aaaa-mm-jj → date française
  const formaterDateBk = (v: unknown): string => {
    if (v == null || v === "") return "";
    const brut = Array.isArray(v) ? String(v[0] ?? "") : String(v);
    if (/^\d{10}$/.test(brut.trim())) {
      const d = new Date(Number(brut.trim()) * 1000);
      if (!Number.isNaN(d.getTime())) return d.toLocaleDateString("fr-FR");
    }
    return brut;
  };

  const texte = (cle: string): string => {
    const v = source[cle];
    if (v == null || v === "") return "";
    return Array.isArray(v) ? v.map(String).join(", ") : String(v);
  };

  const journal = Array.isArray(source["tdc_3043"]) ? (source["tdc_3043"] as Record<string, unknown>[]) : [];
  const lignes: [string, string][] = [
    ["N° de saisie BK", texte("n_de_saisie")],
    ["Statut BlueKango", texte("statut_2") || texte("statut")],
    ["Pilote(s) BK", texte("pilotes_choix_multiple_possible")],
    ["Priorité BK", texte("priorite")],
    ["Date de début", formaterDateBk(source["date_de_debut"])],
    ["Échéance BK", formaterDateBk(source["date_de_fin_previsionnelle"])],
    ["Date de clôture", formaterDateBk(source["date_de_fin_reelle"])],
    ["Sites concernés", texte("sites_concernes_choix_multiple_possible")],
    ["Services concernés", texte("services_concernes_choix_multiple_possible")],
    ["Instances", texte("instances")],
    ["Processus", texte("processus")],
    ["Éléments de preuve", texte("elements_de_preuve")],
    ["Déclarant", texte("utilisateur_declarant")],
  ].filter(([, v]) => v !== "") as [string, string][];

  return (
    <div className="space-y-3">
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
        {lignes.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="whitespace-nowrap text-slate-500">{k}</dt>
            <dd className="break-words text-slate-700">{v}</dd>
          </div>
        ))}
      </dl>

      {journal.length > 0 && (
        <div>
          <div className="text-xs font-semibold text-slate-500">Journal de suivi BK ({journal.length})</div>
          <ul className="mt-2 max-h-80 space-y-2 overflow-y-auto pr-1">
            {journal.map((e, i) => {
              const commentaire = String(e["nouveau_commentaire"] ?? "").trim();
              return (
                <li key={i} className="rounded-md border border-slate-100 bg-slate-50 px-3 py-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-2xs">
                    <span className="font-semibold text-slate-700">{String(e["nomprenom"] ?? "—")}</span>
                    <span className="text-slate-400">{formaterDateBk(e["date"])}</span>
                  </div>
                  {commentaire && (
                    <p className="mt-1 whitespace-pre-line break-words text-xs text-slate-600">{commentaire}</p>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <p className="text-2xs text-slate-400">
        Ces métadonnées sont écrasées à chaque import BlueKango ; votre traitement local
        (état, avancement, preuves, SI) est préservé.
      </p>
    </div>
  );
}

export { COULEUR_ETAT, COULEUR_PRIORITE };
