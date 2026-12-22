import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api } from "@/lib/api";
import type { Action, ConfigBKRead, ResultatImportBK } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import Kanban from "@/components/Kanban";
import type { ColonneKanban } from "@/components/Kanban";
import { ETATS_ACTION, PRIORITES, dateFr, libelle } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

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
};

type Groupe = "etat" | "priorite";

function colonnesKanban(groupe: Groupe): ColonneKanban[] {
  if (groupe === "priorite") return PRIORITES.map((p) => ({ cle: p, titre: libelle(p), classe: COULEUR_PRIORITE[p] }));
  return ETATS_ACTION.map((e) => ({ cle: e, titre: libelle(e), classe: COULEUR_ETAT[e] }));
}

/** Rubrique dédiée aux actions importées de BlueKango (source de vérité : BK,
 * traitement local : état, avancement, preuves… — même fonctionnement que Projets). */
export default function BlueKango() {
  const { siActif } = useSis();
  const [actions, setActions] = useState<Action[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [filtres, setFiltres] = useState({ etat: "", priorite: "" });
  const [fiche, setFiche] = useState<Action | null>(null);
  const [vue, setVue] = useState<"tableau" | "kanban">("tableau");
  const [groupe, setGroupe] = useState<Groupe>("etat");
  const [configBK, setConfigBK] = useState<ConfigBKRead | null>(null);
  const [importBK, setImportBK] = useState(false);

  const charger = useCallback(() => {
    const extra: Record<string, string> = { origine: "bluekango" };
    if (filtres.etat) extra.etat = filtres.etat;
    if (filtres.priorite) extra.priorite = filtres.priorite;
    setErreur(null);
    api
      .get<Action[]>(`/actions${siQuery(siActif, extra)}`)
      .then(setActions)
      .catch((e) => setErreur(e.message));
  }, [siActif, filtres]);

  useEffect(charger, [charger]);

  // La configuration BlueKango n'est visible que des rôles admin/dsi (403 sinon)
  useEffect(() => {
    api.get<ConfigBKRead>("/bluekango/config").then(setConfigBK).catch(() => setConfigBK(null));
  }, []);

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
      else await api.patch(`/actions/${a.id}`, { priorite: colonne });
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  const colonnes = [
    { key: "ref", header: "Réf.", render: (a: Action) => <span className="font-mono text-2xs">{a.reference ?? a.id}</span> },
    { key: "libelle", header: "Action", render: (a: Action) => <button className="font-medium text-primary hover:underline" onClick={() => setFiche(a)}>{a.libelle}</button> },
    { key: "pilote", header: "Responsable", render: (a: Action) => (a as Action & { responsable_nom?: string | null }).responsable_nom ?? "—" },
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
      <Button size="sm" variant="secondary" onClick={(e) => { e.stopPropagation(); setFiche(a); }}>Traiter</Button>
    ) },
  ];

  const dernier = configBK?.dernier_import as Record<string, unknown> | null;

  return (
    <div>
      <PageHeader
        title="BlueKango"
        subtitle="Actions importées de la plateforme BlueKango (source de vérité : BK ; traitement local : état, avancement, preuves)"
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => downloadExport()}>Export Excel</Button>
            {configBK?.configuree && <Button onClick={() => setImportBK(true)}>Importer BlueKango</Button>}
          </div>
        }
      />
      <ErrorBanner message={erreur} />
      {configBK && !configBK.configuree && (
        <div className="mb-4 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
          Intégration non configurée : renseignez la connexion dans <b>Administration → Intégrations</b>,
          puis revenez importer vos actions.
        </div>
      )}
      {dernier && (
        <div className="mb-3 text-2xs text-slate-400">
          Dernier import : {String(dernier.quand ?? dernier.date ?? "—")} — {String(dernier.creees ?? 0)} créée(s),
          {" "}{String(dernier.mises_a_jour ?? 0)} mise(s) à jour sur {String(dernier.total ?? 0)} saisie(s).
        </div>
      )}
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
            </Select>
          </Field>
        )}
      </div>
      <Card className="mb-4">
        <div className="flex flex-wrap items-end gap-3">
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
              cleColonne={(a) => (groupe === "priorite" ? a.priorite : a.etat)}
              carte={(a) => (
                <div className="space-y-1">
                  <div className="font-medium leading-snug">{a.libelle}</div>
                  <div className="flex flex-wrap items-center gap-1">
                    {groupe !== "priorite" && <Badge className={COULEUR_PRIORITE[a.priorite] ?? ""}>{libelle(a.priorite)}</Badge>}
                    {groupe !== "etat" && <Badge className={COULEUR_ETAT[a.etat]}>{libelle(a.etat)}</Badge>}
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
              onDepot={deplacer}
              onClicCarte={(a) => setFiche(a)}
            />
          </Card>
        )
      ) : (
        <Card>
          {actions == null ? <Spinner /> : <DataTable columns={colonnes} rows={actions} keyOf={(a) => a.id} />}
        </Card>
      )}
      <FicheActionBK
        open={fiche != null}
        action={fiche}
        onClose={() => setFiche(null)}
        onEnregistre={charger}
      />
      <ModalImportBK
        open={importBK}
        onClose={() => setImportBK(false)}
        config={configBK}
        onImporte={charger}
      />
    </div>
  );
}

function downloadExport() {
  window.open("/api/v1/ops/exports/actions?format_export=xlsx", "_blank");
}

/** Fiche de traitement d'une action BlueKango (édition locale + métadonnées BK). */
function FicheActionBK({ open, action, onClose, onEnregistre }: {
  open: boolean;
  action: Action | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const { sis } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ libelle: "", description: "", priorite: "moyenne", date_cible: "", etat: "a_faire", avancement: 0, si_ids: [] as number[] });

  useEffect(() => {
    if (action) {
      setForm({
        libelle: action.libelle,
        description: action.description ?? "",
        priorite: action.priorite,
        date_cible: action.date_cible ?? "",
        etat: action.etat,
        avancement: action.avancement,
        si_ids: action.si_ids,
      });
    }
    setErreur(null);
  }, [action, open]);

  if (!action) return null;

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    if (!action) return;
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
    <Modal open={open} title={`Traiter l'action ${action.reference ?? ""}`} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Intitulé de l'action">
          <Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required maxLength={300} />
        </Field>
        <Field label="Description">
          <Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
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
        <BlocSourceBK action={action} />
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Enregistrer</Button>
        </div>
      </form>
    </Modal>
  );
}

function ModalImportBK({ open, onClose, config, onImporte }: {
  open: boolean;
  onClose: () => void;
  config: ConfigBKRead | null;
  onImporte: () => void;
}) {
  const [depuisDernier, setDepuisDernier] = useState(true);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [resultat, setResultat] = useState<ResultatImportBK | null>(null);

  useEffect(() => {
    if (open) { setErreur(null); setResultat(null); setDepuisDernier(true); }
  }, [open]);

  async function importer() {
    setEnCours(true);
    setErreur(null);
    try {
      const r = await api.post<ResultatImportBK>("/bluekango/importer", { depuis_dernier: depuisDernier });
      setResultat(r);
      onImporte();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    } finally {
      setEnCours(false);
    }
  }

  return (
    <Modal open={open} title="Importer les actions BlueKango" onClose={onClose}>
      <ErrorBanner message={erreur} />
      {resultat ? (
        <div className="space-y-3">
          <div className="rounded-md border border-green-200 bg-green-50 p-3 text-sm text-green-800">
            Import terminé : {resultat.creees} action(s) créée(s), {resultat.mises_a_jour} mise(s) à jour
            {resultat.ignorees > 0 && `, ${resultat.ignorees} ignorée(s)`} sur {resultat.total} saisie(s) BlueKango.
          </div>
          {resultat.erreurs.length > 0 && (
            <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              <ul className="list-disc pl-4">
                {resultat.erreurs.map((e, i) => <li key={i}>{e}</li>)}
              </ul>
            </div>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setResultat(null)}>Nouvel import</Button>
            <Button onClick={onClose}>Fermer</Button>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-sm text-slate-600">
            Les saisies de la BlueApp n° {config?.export_id} sont importées dans cette rubrique
            (références <span className="font-mono text-2xs">BK-…</span>). BlueKango reste la source de
            vérité : les champs mappés (intitulé, état, priorité, dates, pilote) sont écrasés à chaque
            import ; les éléments locaux de PilotageSI (rattachements SI, preuves, avancement) sont préservés.
          </p>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={depuisDernier} onChange={(e) => setDepuisDernier(e.target.checked)} />
            Uniquement les modifications depuis le dernier import
            {config?.dernier_import && (
              <span className="text-2xs text-slate-400">
                (dernier : {String((config.dernier_import as Record<string, unknown>).quand ?? "—")})
              </span>
            )}
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={onClose}>Annuler</Button>
            <Button onClick={importer} disabled={enCours}>{enCours ? "Import en cours…" : "Lancer l'import"}</Button>
          </div>
        </div>
      )}
    </Modal>
  );
}

/** Métadonnées brutes de la saisie BlueKango d'origine (lecture seule). */
function BlocSourceBK({ action }: { action: Action }) {
  if (action.origine !== "bluekango" || !action.source_data) return null;
  let source: Record<string, unknown>;
  try {
    source = JSON.parse(action.source_data);
  } catch {
    return null;
  }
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
    ["Sites concernés", texte("sites_concernes_choix_multiple_possible")],
    ["Services concernés", texte("services_concernes_choix_multiple_possible")],
    ["Instances", texte("instances")],
    ["Processus", texte("processus")],
    ["Éléments de preuve", texte("elements_de_preuve")],
    ["Déclarant", texte("utilisateur_declarant")],
  ].filter(([, v]) => v !== "") as [string, string][];

  return (
    <div className="rounded-md border border-border bg-slate-50 p-3">
      <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
        Source BlueKango (écrasée à chaque import)
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
        {lignes.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-slate-500">{k}</dt>
            <dd className="text-slate-700">{v}</dd>
          </div>
        ))}
      </dl>
      {journal.length > 0 && (
        <div className="mt-2">
          <div className="text-xs font-semibold text-slate-500">Journal de suivi BK ({journal.length})</div>
          <ul className="mt-1 max-h-32 space-y-0.5 overflow-y-auto text-2xs text-slate-600">
            {journal.map((e, i) => (
              <li key={i}>{String(e["date"] ?? "")} — {String(e["nomprenom"] ?? "")} : {String(e["nouveau_commentaire"] ?? "")}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
