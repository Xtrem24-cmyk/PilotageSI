import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { api } from "@/lib/api";
import type { Aipd, AipdMesure, AipdRisque, Autorisation, Charte, CharteAcceptation, DocumentGed, SI } from "@/lib/types";
import {
  Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea,
} from "@/components/ui";
import { RISQUES_RESIDUELS, STATUTS_AIPD, STATUTS_AUTORISATION, TYPES_AUTORISATION, dateFr, libelle } from "@/lib/format";
import { useSis } from "@/hooks/useSis";
import Rattachements from "@/components/Rattachements";

function BadgeStatut({ statut }: { statut: string }) {
  const couleurs: Record<string, string> = {
    brouillon: "bg-slate-100 text-slate-700",
    en_cours: "bg-blue-100 text-blue-700",
    soumise: "bg-amber-100 text-amber-700",
    validee: "bg-green-100 text-green-700",
    valide: "bg-green-100 text-green-700",
    refusee: "bg-red-100 text-red-700",
    refuse: "bg-red-100 text-red-700",
    a_revoir: "bg-amber-100 text-amber-700",
    revoquee: "bg-slate-200 text-slate-600",
    expiree: "bg-slate-200 text-slate-600",
    en_attente: "bg-slate-100 text-slate-600",
  };
  return <Badge className={couleurs[statut] ?? "bg-slate-100 text-slate-700"}>{libelle(statut)}</Badge>;
}

function ChoixSis({ siIds, onChange }: { siIds: number[]; onChange: (ids: number[]) => void }) {
  const { sis } = useSis();
  if (sis.length === 0) return null;
  return (
    <Field label="Établissements concernés">
      <div className="flex flex-wrap gap-3">
        {sis.map((s: SI) => (
          <label key={s.id} className="flex items-center gap-1.5 text-sm">
            <input
              type="checkbox"
              checked={siIds.includes(s.id)}
              onChange={(e) => onChange(e.target.checked ? [...siIds, s.id] : siIds.filter((i) => i !== s.id))}
            />
            {s.nom}
          </label>
        ))}
      </div>
    </Field>
  );
}

// ==================================================================== AIPD

function FormulaireAipd({ open, onClose, initial, onEnregistre }: {
  open: boolean;
  onClose: () => void;
  initial: Aipd | null;
  onEnregistre: () => void;
}) {
  const { siActif } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    titre: "", traitement: "", description: "", statut: "brouillon", risque_residuel: "",
    consultation_cnil: false, mesures: "", date_validation: "", si_ids: [] as number[],
  });

  useEffect(() => {
    if (open) {
      setForm(initial ? {
        titre: initial.titre, traitement: initial.traitement ?? "", description: initial.description ?? "",
        statut: initial.statut, risque_residuel: initial.risque_residuel ?? "",
        consultation_cnil: initial.consultation_cnil, mesures: initial.mesures ?? "",
        date_validation: initial.date_validation ?? "", si_ids: initial.si_ids ?? [],
      } : {
        titre: "", traitement: "", description: "", statut: "brouillon", risque_residuel: "",
        consultation_cnil: false, mesures: "", date_validation: "", si_ids: siActif ? [siActif] : [],
      });
      setErreur(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initial]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    const payload = {
      ...form,
      traitement: form.traitement || null,
      description: form.description || null,
      risque_residuel: form.risque_residuel || null,
      mesures: form.mesures || null,
      date_validation: form.date_validation || null,
    };
    try {
      if (initial) await api.patch(`/rgpd/aipds/${initial.id}`, payload);
      else await api.post("/rgpd/aipds", payload);
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={initial ? "Modifier l'AIPD" : "Nouvelle AIPD"} onClose={onClose} wide>
      <form onSubmit={soumettre} className="space-y-3">
        <ErrorBanner message={erreur} />
        <Field label="Titre *">
          <Input value={form.titre} onChange={(e) => setForm({ ...form, titre: e.target.value })} required maxLength={200} />
        </Field>
        <Field label="Traitement concerné">
          <Input value={form.traitement} onChange={(e) => setForm({ ...form, traitement: e.target.value })} maxLength={200} />
        </Field>
        <Field label="Description">
          <Textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Statut">
            <Select value={form.statut} onChange={(e) => setForm({ ...form, statut: e.target.value })}>
              {STATUTS_AIPD.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
            </Select>
          </Field>
          <Field label="Risque résiduel">
            <Select value={form.risque_residuel} onChange={(e) => setForm({ ...form, risque_residuel: e.target.value })}>
              <option value="">—</option>
              {RISQUES_RESIDUELS.map((r) => <option key={r} value={r}>{libelle(r)}</option>)}
            </Select>
          </Field>
        </div>
        <Field label="Mesures prévues">
          <Textarea rows={2} value={form.mesures} onChange={(e) => setForm({ ...form, mesures: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 items-end gap-3">
          <Field label="Date de validation">
            <Input type="date" value={form.date_validation} onChange={(e) => setForm({ ...form, date_validation: e.target.value })} />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.consultation_cnil} onChange={(e) => setForm({ ...form, consultation_cnil: e.target.checked })} />
            Consultation CNIL
          </label>
        </div>
        <ChoixSis siIds={form.si_ids} onChange={(si_ids) => setForm({ ...form, si_ids })} />
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">{initial ? "Enregistrer" : "Créer"}</Button>
        </div>
      </form>
    </Modal>
  );
}

function FormulaireRisque({ open, onClose, aipdId, initial, onEnregistre }: {
  open: boolean;
  onClose: () => void;
  aipdId: number;
  initial: AipdRisque | null;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    nom: "", description: "", gravite: 2, vraisemblance: 2, mesures_prevues: "", mesures_appliquees: "",
    gravite_residuelle: "" as string, vraisemblance_residuelle: "" as string,
  });

  useEffect(() => {
    if (open) {
      setForm(initial ? {
        nom: initial.nom, description: initial.description ?? "", gravite: initial.gravite,
        vraisemblance: initial.vraisemblance, mesures_prevues: initial.mesures_prevues ?? "",
        mesures_appliquees: initial.mesures_appliquees ?? "",
        gravite_residuelle: initial.gravite_residuelle ? String(initial.gravite_residuelle) : "",
        vraisemblance_residuelle: initial.vraisemblance_residuelle ? String(initial.vraisemblance_residuelle) : "",
      } : {
        nom: "", description: "", gravite: 2, vraisemblance: 2, mesures_prevues: "", mesures_appliquees: "",
        gravite_residuelle: "", vraisemblance_residuelle: "",
      });
      setErreur(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initial]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    const payload: Record<string, unknown> = {
      nom: form.nom,
      description: form.description || null,
      gravite: form.gravite,
      vraisemblance: form.vraisemblance,
      mesures_prevues: form.mesures_prevues || null,
      mesures_appliquees: form.mesures_appliquees || null,
      gravite_residuelle: form.gravite_residuelle ? Number(form.gravite_residuelle) : null,
      vraisemblance_residuelle: form.vraisemblance_residuelle ? Number(form.vraisemblance_residuelle) : null,
    };
    try {
      if (initial) await api.patch(`/rgpd/aipds/${aipdId}/risques/${initial.id}`, payload);
      else await api.post(`/rgpd/aipds/${aipdId}/risques`, payload);
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  const niveau = (nom: string) => (
    <Select value={String(form[nom as "gravite" | "vraisemblance"])} onChange={(e) => setForm({ ...form, [nom]: Number(e.target.value) })}>
      {[1, 2, 3, 4].map((n) => <option key={n} value={n}>{n} — {["Négligeable", "Limité", "Important", "Majeur"][n - 1]}</option>)}
    </Select>
  );

  return (
    <Modal open={open} title={initial ? "Modifier le risque" : "Nouveau risque"} onClose={onClose}>
      <form onSubmit={soumettre} className="space-y-3">
        <ErrorBanner message={erreur} />
        <Field label="Nom du risque *">
          <Input value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required maxLength={200} />
        </Field>
        <Field label="Description">
          <Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Gravité">{niveau("gravite")}</Field>
          <Field label="Vraisemblance">{niveau("vraisemblance")}</Field>
        </div>
        <Field label="Mesures prévues">
          <Textarea rows={2} value={form.mesures_prevues} onChange={(e) => setForm({ ...form, mesures_prevues: e.target.value })} />
        </Field>
        <Field label="Mesures appliquées">
          <Textarea rows={2} value={form.mesures_appliquees} onChange={(e) => setForm({ ...form, mesures_appliquees: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Gravité résiduelle">
            <Select value={form.gravite_residuelle} onChange={(e) => setForm({ ...form, gravite_residuelle: e.target.value })}>
              <option value="">—</option>
              {[1, 2, 3, 4].map((n) => <option key={n} value={n}>{n}</option>)}
            </Select>
          </Field>
          <Field label="Vraisemblance résiduelle">
            <Select value={form.vraisemblance_residuelle} onChange={(e) => setForm({ ...form, vraisemblance_residuelle: e.target.value })}>
              <option value="">—</option>
              {[1, 2, 3, 4].map((n) => <option key={n} value={n}>{n}</option>)}
            </Select>
          </Field>
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">{initial ? "Enregistrer" : "Ajouter"}</Button>
        </div>
      </form>
    </Modal>
  );
}

function DetailAipd({ aipd, onClose, onModifie, onSupprime }: {
  aipd: Aipd;
  onClose: () => void;
  onModifie: (a: Aipd) => void;
  onSupprime: (a: Aipd) => void;
}) {
  const { siActif } = useSis();
  const [risques, setRisques] = useState<AipdRisque[]>([]);
  const [documents, setDocuments] = useState<DocumentGed[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [risqueOuvert, setRisqueOuvert] = useState(false);
  const [risqueEdite, setRisqueEdite] = useState<AipdRisque | null>(null);
  const fichierRef = useRef<HTMLInputElement>(null);
  const [liaisonOuverte, setLiaisonOuverte] = useState(false);
  const [gedDocs, setGedDocs] = useState<DocumentGed[] | null>(null);
  const [selection, setSelection] = useState<number[]>([]);
  const [mesures, setMesures] = useState<AipdMesure[]>([]);
  const [mesureOuverte, setMesureOuverte] = useState(false);

  const charger = useCallback(() => {
    setErreur(null);
    Promise.all([
      api
        .get<AipdRisque[]>(`/rgpd/aipds/${aipd.id}/risques`)
        .then((r) => setRisques(Array.isArray(r) ? r : []))
        .catch(() => setRisques([])),
      api
        .get<AipdMesure[]>(`/rgpd/aipds/${aipd.id}/mesures`)
        .then((m) => setMesures(Array.isArray(m) ? m : []))
        .catch(() => setMesures([])),
      api.get<DocumentGed[]>(`/rgpd/aipds/${aipd.id}/documents`),
    ])
      .then(([, , d]) => setDocuments(d))
      .catch((e) => setErreur(e instanceof Error ? e.message : "Erreur"));
  }, [aipd.id]);

  useEffect(charger, [charger]);

  async function supprimerRisque(r: AipdRisque) {
    if (!confirm(`Supprimer le risque « ${r.nom} » ?`)) return;
    try {
      await api.del(`/rgpd/aipds/${aipd.id}/risques/${r.id}`);
      charger();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function supprimerMesure(m: AipdMesure) {
    if (!confirm(`Supprimer la mesure « ${m.libelle} » ?`)) return;
    try {
      await api.del(`/rgpd/mesures/${m.id}`);
      charger();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function envoyerFichier(f: File | undefined) {
    if (!f) return;
    setErreur(null);
    setMessage(null);
    try {
      const data = new FormData();
      data.append("fichier", f);
      await api.post(`/rgpd/aipds/${aipd.id}/documents`, data, true);
      setMessage("Pièce jointe déposée dans la GED (catégorie RGPD).");
      charger();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur d'envoi");
    } finally {
      if (fichierRef.current) fichierRef.current.value = "";
    }
  }

  function ouvrirLiaison() {
    setSelection([]);
    setGedDocs(null);
    setLiaisonOuverte(true);
    api.get<DocumentGed[]>("/ged").then(setGedDocs).catch((e) => setErreur(e instanceof Error ? e.message : "Erreur"));
  }

  async function lierDocuments() {
    if (selection.length === 0) return;
    setErreur(null);
    try {
      await api.post(`/rgpd/aipds/${aipd.id}/documents/lier`, { document_ids: selection });
      setMessage(`${selection.length} document(s) GED rattaché(s) à l'AIPD.`);
      setLiaisonOuverte(false);
      charger();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function supprimer() {
    if (!confirm(`Supprimer l'AIPD « ${aipd.titre} » ? Les pièces jointes resteront dans la GED.`)) return;
    try {
      await api.del(`/rgpd/aipds/${aipd.id}`);
      onSupprime(aipd);
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open title={`AIPD — ${aipd.titre}`} onClose={onClose} wide>
      <div className="space-y-4">
        <ErrorBanner message={erreur} />
        {message && <div className="rounded border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{message}</div>}
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <BadgeStatut statut={aipd.statut} />
          {aipd.traitement && <span className="text-slate-600">Traitement : {aipd.traitement}</span>}
          {aipd.risque_residuel && <Badge className="bg-orange-100 text-orange-700">Risque résiduel : {libelle(aipd.risque_residuel)}</Badge>}
          {aipd.consultation_cnil && <Badge className="bg-purple-100 text-purple-700">Consultation CNIL</Badge>}
        </div>
        {aipd.description && <p className="whitespace-pre-wrap text-sm text-slate-600">{aipd.description}</p>}
        {aipd.mesures && (
          <div className="text-sm"><span className="font-medium">Mesures : </span><span className="whitespace-pre-wrap text-slate-600">{aipd.mesures}</span></div>
        )}
        <div className="flex gap-2">
          <Button variant="secondary" onClick={() => onModifie(aipd)}>✎ Modifier</Button>
          <Button variant="danger" onClick={supprimer}>✕ Supprimer</Button>
        </div>

        <Card title={`Risques analysés (${risques.length})`} actions={
          <Button size="sm" onClick={() => { setRisqueEdite(null); setRisqueOuvert(true); }}>+ Ajouter un risque</Button>
        }>
          {risques.length === 0 ? (
            <p className="text-sm text-slate-500">Aucun risque analysé pour le moment.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-xs uppercase text-slate-500">
                  <th className="py-1.5 pr-2">Risque</th><th className="pr-2">G×V</th><th className="pr-2">Crit.</th>
                  <th className="pr-2">Résiduel</th><th className="pr-2">Mesures appliquées</th><th />
                </tr>
              </thead>
              <tbody>
                {risques.map((r) => (
                  <tr key={r.id} className="border-b last:border-0">
                    <td className="py-1.5 pr-2">
                      <div className="font-medium">{r.nom}</div>
                      {r.description && <div className="text-xs text-slate-500">{r.description}</div>}
                    </td>
                    <td className="pr-2">{r.gravite}×{r.vraisemblance}</td>
                    <td className="pr-2">
                      <Badge className={r.criticite >= 9 ? "bg-red-100 text-red-700" : r.criticite >= 6 ? "bg-amber-100 text-amber-700" : "bg-green-100 text-green-700"}>
                        {r.criticite}
                      </Badge>
                    </td>
                    <td className="pr-2">{r.criticite_residuelle ?? "—"}</td>
                    <td className="pr-2 text-xs text-slate-600">{r.mesures_appliquees ?? "—"}</td>
                    <td className="whitespace-nowrap pr-2 text-right">
                      <button className="mr-2" title="Modifier" onClick={() => { setRisqueEdite(r); setRisqueOuvert(true); }}>✎</button>
                      <button className="text-red-600" title="Supprimer" onClick={() => supprimerRisque(r)}>✕</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card title={`Mesures de protection (${mesures.length})`} actions={
          <Button size="sm" onClick={() => setMesureOuverte(true)}>+ Ajouter une mesure</Button>
        }>
          {mesures.length === 0 ? (
            <p className="text-sm text-slate-500">Aucune mesure. Ajoutez les mesures issues de l'analyse ou du catalogue (CNIL / ANSSI).</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-xs uppercase text-slate-500">
                  <th className="py-1.5 pr-2">Mesure</th><th className="pr-2">Type</th><th className="pr-2">Statut</th>
                  <th className="pr-2">Responsable</th><th className="pr-2">Détail</th><th />
                </tr>
              </thead>
              <tbody>
                {mesures.map((m) => (
                  <tr key={m.id} className="border-b last:border-0">
                    <td className="py-1.5 pr-2 font-medium">{m.libelle}</td>
                    <td className="pr-2"><Badge>{libelle(m.type)}</Badge></td>
                    <td className="pr-2">
                      <Select
                        className="w-44 px-2 py-1 text-xs"
                        value={m.statut}
                        onChange={async (e) => {
                          try {
                            await api.patch(`/rgpd/mesures/${m.id}`, { statut: e.target.value });
                            charger();
                          } catch (err) {
                            setErreur(err instanceof Error ? err.message : "Erreur");
                          }
                        }}
                      >
                        <option value="prevue">Prévue</option>
                        <option value="en_cours">En cours de mise en œuvre</option>
                        <option value="mise_en_oeuvre">Mise en œuvre</option>
                        <option value="non_retenue">Non retenue</option>
                      </Select>
                    </td>
                    <td className="pr-2 text-xs">{m.responsable ?? "—"}</td>
                    <td className="pr-2 text-xs text-slate-600">{m.description ?? "—"}</td>
                    <td className="text-right">
                      <button className="text-red-600" title="Supprimer" onClick={() => supprimerMesure(m)}>✕</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card title={`Pièces jointes GED (${documents.length})`} actions={
          <>
            <input ref={fichierRef} type="file" className="hidden" onChange={(e) => envoyerFichier(e.target.files?.[0])} />
            <Button size="sm" variant="secondary" onClick={() => fichierRef.current?.click()}>📎 Joindre un fichier</Button>
            <Button size="sm" variant="secondary" onClick={ouvrirLiaison}>🔗 Lier un document GED</Button>
          </>
        }>
          {documents.length === 0 ? (
            <p className="text-sm text-slate-500">Aucune pièce jointe. Les fichiers ajoutés sont intégrés automatiquement à la GED (catégorie RGPD).</p>
          ) : (
            <ul className="text-sm">
              {documents.map((d) => (
                <li key={d.id} className="flex items-center justify-between border-b py-1.5 last:border-0">
                  <span>📄 {d.titre} <span className="text-xs text-slate-400">v{d.version_courante}</span></span>
                  <span className="text-xs text-slate-400">GED — catégorie RGPD</span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Rattachements objetType="aipd" objetId={aipd.id} origine="rgpd" siId={siActif} />
      </div>

      <FormulaireMesure
        open={mesureOuverte}
        aipdId={aipd.id}
        onClose={() => setMesureOuverte(false)}
        onEnregistre={charger}
      />

      <FormulaireRisque
        open={risqueOuvert}
        onClose={() => setRisqueOuvert(false)}
        aipdId={aipd.id}
        initial={risqueEdite}
        onEnregistre={charger}
      />

      <Modal open={liaisonOuverte} title="Lier des documents GED à l'AIPD" onClose={() => setLiaisonOuverte(false)} wide>
        <ErrorBanner message={erreur} />
        {gedDocs == null ? (
          <Spinner label="Chargement de la GED…" />
        ) : gedDocs.length === 0 ? (
          <p className="text-sm text-slate-500">Aucun document dans la GED. Déposez d'abord un fichier via « Joindre un fichier ».</p>
        ) : (
          <div className="max-h-80 space-y-1 overflow-y-auto rounded-md border border-border p-2">
            {gedDocs.map((d) => (
              <label key={d.id} className="flex items-center gap-2 rounded px-2 py-1.5 text-sm hover:bg-slate-50">
                <input
                  type="checkbox"
                  checked={selection.includes(d.id)}
                  onChange={(e) =>
                    setSelection(e.target.checked ? [...selection, d.id] : selection.filter((i) => i !== d.id))
                  }
                />
                <span className="font-medium">{d.titre}</span>
                <span className="text-2xs text-slate-400">v{d.version_courante}</span>
              </label>
            ))}
          </div>
        )}
        <div className="flex justify-end gap-2 pt-3">
          <Button variant="secondary" onClick={() => setLiaisonOuverte(false)}>Annuler</Button>
          <Button onClick={lierDocuments} disabled={selection.length === 0}>
            Lier {selection.length > 0 ? `${selection.length} document(s)` : ""}
          </Button>
        </div>
      </Modal>
    </Modal>
  );
}

const CATALOGUE_LOCAL: string[] = [];

/**
 * Formulaire d'ajout d'une mesure de protection à une AIPD.
 * Sélection dans le catalogue CNIL/ANSSI (chargé depuis l'API) ou saisie libre.
 */
function FormulaireMesure({ open, aipdId, onClose, onEnregistre }: {
  open: boolean;
  aipdId: number;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [catalogue, setCatalogue] = useState<string[]>(CATALOGUE_LOCAL);
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ libelle: "", type: "technique", statut: "prevue", responsable: "", description: "" });

  useEffect(() => {
    if (open) {
      setForm({ libelle: "", type: "technique", statut: "prevue", responsable: "", description: "" });
      setErreur(null);
      api
        .get<{ mesures: string[] }>("/rgpd/mesures/catalogue")
        .then((c) => setCatalogue(Array.isArray(c?.mesures) ? c.mesures : []))
        .catch(() => setCatalogue([]));
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    if (!form.libelle.trim()) {
      setErreur("Sélectionnez une mesure du catalogue ou saisissez un libellé.");
      return;
    }
    setErreur(null);
    try {
      await api.post(`/rgpd/aipds/${aipdId}/mesures`, {
        libelle: form.libelle.trim(),
        type: form.type,
        statut: form.statut,
        responsable: form.responsable || null,
        description: form.description || null,
      });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Ajouter une mesure de protection" onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Mesure du catalogue (CNIL / ANSSI)">
          <Select
            value={catalogue.includes(form.libelle) ? form.libelle : ""}
            onChange={(e) => setForm({ ...form, libelle: e.target.value })}
          >
            <option value="">— Saisie libre ou sélection —</option>
            {catalogue.map((m) => <option key={m} value={m}>{m}</option>)}
          </Select>
        </Field>
        <Field label="Ou libellé libre">
          <Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} placeholder="Mesure spécifique…" />
        </Field>
        <div className="grid grid-cols-3 gap-3">
          <Field label="Type">
            <Select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
              <option value="technique">Technique</option>
              <option value="organisationnelle">Organisationnelle</option>
              <option value="juridique">Juridique</option>
            </Select>
          </Field>
          <Field label="Statut">
            <Select value={form.statut} onChange={(e) => setForm({ ...form, statut: e.target.value })}>
              <option value="prevue">Prévue</option>
              <option value="en_cours">En cours</option>
              <option value="mise_en_oeuvre">Mise en œuvre</option>
              <option value="non_retenue">Non retenue</option>
            </Select>
          </Field>
          <Field label="Responsable">
            <Input value={form.responsable} onChange={(e) => setForm({ ...form, responsable: e.target.value })} />
          </Field>
        </div>
        <Field label="Description / détail">
          <Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Ajouter la mesure</Button>
        </div>
      </form>
    </Modal>
  );
}

// ============================================================ Autorisations

function FormulaireAutorisation({ open, onClose, onEnregistre }: {
  open: boolean;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const { siActif } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    titre: "", type: "acces_repertoire", description: "", beneficiaire: "", date_expiration: "",
    etapes: "Validation hiérarchique\nAvis DPO\nValidation RSSI", si_ids: [] as number[],
  });

  useEffect(() => {
    if (open) {
      setForm({
        titre: "", type: "acces_repertoire", description: "", beneficiaire: "", date_expiration: "",
        etapes: "Validation hiérarchique\nAvis DPO\nValidation RSSI", si_ids: siActif ? [siActif] : [],
      });
      setErreur(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      await api.post("/rgpd/autorisations", {
        titre: form.titre,
        type: form.type,
        description: form.description || null,
        beneficiaire: form.beneficiaire || null,
        date_expiration: form.date_expiration || null,
        etapes: form.etapes.split("\n").map((n) => n.trim()).filter(Boolean),
        si_ids: form.si_ids,
      });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Nouvelle autorisation spécifique" onClose={onClose} wide>
      <form onSubmit={soumettre} className="space-y-3">
        <ErrorBanner message={erreur} />
        <div className="grid grid-cols-2 gap-3">
          <Field label="Titre *">
            <Input value={form.titre} onChange={(e) => setForm({ ...form, titre: e.target.value })} required maxLength={200} />
          </Field>
          <Field label="Type *">
            <Select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
              {TYPES_AUTORISATION.map((t) => <option key={t} value={t}>{libelle(t)}</option>)}
            </Select>
          </Field>
        </div>
        <Field label="Bénéficiaire">
          <Input value={form.beneficiaire} onChange={(e) => setForm({ ...form, beneficiaire: e.target.value })} maxLength={200} />
        </Field>
        <Field label="Description">
          <Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <Field label="Date d'expiration">
          <Input type="date" value={form.date_expiration} onChange={(e) => setForm({ ...form, date_expiration: e.target.value })} />
        </Field>
        <Field label="Étapes de validation (une par ligne)">
          <Textarea rows={4} value={form.etapes} onChange={(e) => setForm({ ...form, etapes: e.target.value })} />
        </Field>
        <ChoixSis siIds={form.si_ids} onChange={(si_ids) => setForm({ ...form, si_ids })} />
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Créer (brouillon)</Button>
        </div>
      </form>
    </Modal>
  );
}

function DetailAutorisation({ autorisation, onClose, onModifie }: {
  autorisation: Autorisation;
  onClose: () => void;
  onModifie: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [etapeCible, setEtapeCible] = useState<Autorisation["etapes"][0] | null>(null);
  const [decision, setDecision] = useState<"valide" | "refuse">("valide");
  const [commentaire, setCommentaire] = useState("");
  const [revocationOuverte, setRevocationOuverte] = useState(false);
  const [commentaireRevocation, setCommentaireRevocation] = useState("");

  async function recharger() {
    onModifie();
    onClose();
  }

  async function soumettre() {
    setErreur(null);
    try {
      await api.post(`/rgpd/autorisations/${autorisation.id}/soumettre`);
      setMessage("Autorisation soumise au workflow de validation.");
      onModifie();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function supprimer() {
    if (!confirm(`Supprimer l'autorisation « ${autorisation.titre} » ?`)) return;
    try {
      await api.del(`/rgpd/autorisations/${autorisation.id}`);
      onModifie();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function traiterEtape() {
    if (!etapeCible) return;
    setErreur(null);
    try {
      await api.post(`/rgpd/autorisations/etapes/${etapeCible.id}/traiter`, { decision, commentaire: commentaire || null });
      setEtapeCible(null);
      setCommentaire("");
      onModifie();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function revoquer() {
    setErreur(null);
    try {
      await api.post(`/rgpd/autorisations/${autorisation.id}/revoquer`, { commentaire: commentaireRevocation || null });
      setRevocationOuverte(false);
      onModifie();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  const traitees = autorisation.etapes.filter((e) => e.statut === "valide").length;

  return (
    <Modal open title={`Autorisation — ${autorisation.titre}`} onClose={onClose} wide>
      <div className="space-y-4">
        <ErrorBanner message={erreur} />
        {message && <div className="rounded border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{message}</div>}
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <BadgeStatut statut={autorisation.statut} />
          <Badge className="bg-slate-100 text-slate-700">{libelle(autorisation.type)}</Badge>
          {autorisation.beneficiaire && <span className="text-slate-600">Bénéficiaire : {autorisation.beneficiaire}</span>}
          {autorisation.date_expiration && <span className="text-slate-600">Expire le {dateFr(autorisation.date_expiration)}</span>}
          {autorisation.demandeur_nom && <span className="text-slate-500">Demandée par {autorisation.demandeur_nom}</span>}
        </div>
        {autorisation.description && <p className="whitespace-pre-wrap text-sm text-slate-600">{autorisation.description}</p>}
        {autorisation.commentaire_decision && (
          <p className="text-sm text-slate-600"><span className="font-medium">Décision : </span>{autorisation.commentaire_decision}</p>
        )}

        <div className="flex flex-wrap gap-2">
          {autorisation.statut === "brouillon" && <Button onClick={soumettre}>▶ Soumettre au workflow</Button>}
          {(autorisation.statut === "brouillon" || autorisation.statut === "refusee") && (
            <Button variant="danger" onClick={supprimer}>✕ Supprimer</Button>
          )}
          {autorisation.statut === "validee" && (
            <Button variant="secondary" onClick={() => { setCommentaireRevocation(""); setRevocationOuverte(true); }}>Révoquer…</Button>
          )}
        </div>

        <Card title={`Workflow de validation (${traitees}/${autorisation.etapes.length} étapes validées)`}>
          <ol className="space-y-2 text-sm">
            {autorisation.etapes.map((e) => (
              <li key={e.id} className="flex items-start justify-between gap-2 border-b pb-2 last:border-0">
                <div>
                  <div className="font-medium">{e.ordre}. {e.nom}</div>
                  {e.valideur_nom && <div className="text-xs text-slate-500">Par {e.valideur_nom}{e.traite_le ? ` — ${dateFr(e.traite_le.slice(0, 10))}` : ""}</div>}
                  {e.commentaire && <div className="text-xs italic text-slate-500">« {e.commentaire} »</div>}
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <BadgeStatut statut={e.statut} />
                  {autorisation.statut === "soumise" && e.statut === "en_attente" && (
                    <>
                      <button
                        className="text-green-600"
                        title="Valider cette étape"
                        onClick={() => { setEtapeCible(e); setDecision("valide"); setCommentaire(""); }}
                      >✔</button>
                      <button
                        className="text-red-600"
                        title="Refuser cette étape"
                        onClick={() => { setEtapeCible(e); setDecision("refuse"); setCommentaire(""); }}
                      >✕</button>
                    </>
                  )}
                </div>
              </li>
            ))}
          </ol>
        </Card>
      </div>

      <Modal
        open={etapeCible !== null}
        title={decision === "valide" ? `Valider « ${etapeCible?.nom ?? ""} »` : `Refuser « ${etapeCible?.nom ?? ""} »`}
        onClose={() => setEtapeCible(null)}
      >
        <div className="space-y-3">
          <Field label="Commentaire (facultatif)">
            <Textarea rows={2} value={commentaire} onChange={(e) => setCommentaire(e.target.value)} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setEtapeCible(null)}>Annuler</Button>
            <Button onClick={traiterEtape} className={decision === "refuse" ? "bg-red-600 hover:bg-red-700" : ""}>
              {decision === "valide" ? "Valider l'étape" : "Refuser l'étape"}
            </Button>
          </div>
        </div>
      </Modal>

      <Modal open={revocationOuverte} title="Révoquer l'autorisation" onClose={() => setRevocationOuverte(false)}>
        <div className="space-y-3">
          <p className="text-sm text-slate-600">L'accès ou l'usage associé doit être retiré. Cette action est traçable.</p>
          <Field label="Commentaire">
            <Textarea rows={2} value={commentaireRevocation} onChange={(e) => setCommentaireRevocation(e.target.value)} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setRevocationOuverte(false)}>Annuler</Button>
            <Button variant="danger" onClick={revoquer}>Révoquer</Button>
          </div>
        </div>
      </Modal>
    </Modal>
  );
}

// ================================================================= Chartes

function FormulaireCharte({ open, onClose, initial, onEnregistre }: {
  open: boolean;
  onClose: () => void;
  initial: Charte | null;
  onEnregistre: () => void;
}) {
  const { siActif } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    titre: "", version: "1.0", description: "", obligatoire: true, date_application: "", si_ids: [] as number[],
  });

  useEffect(() => {
    if (open) {
      setForm(initial ? {
        titre: initial.titre, version: initial.version, description: initial.description ?? "",
        obligatoire: initial.obligatoire, date_application: initial.date_application ?? "",
        si_ids: initial.si_ids ?? [],
      } : {
        titre: "", version: "1.0", description: "", obligatoire: true, date_application: "",
        si_ids: siActif ? [siActif] : [],
      });
      setErreur(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initial]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    const payload = {
      titre: form.titre,
      version: form.version,
      description: form.description || null,
      obligatoire: form.obligatoire,
      date_application: form.date_application || null,
      si_ids: form.si_ids,
    };
    try {
      if (initial) await api.patch(`/rgpd/chartes/${initial.id}`, payload);
      else await api.post("/rgpd/chartes", payload);
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={initial ? "Modifier la charte" : "Nouvelle charte"} onClose={onClose}>
      <form onSubmit={soumettre} className="space-y-3">
        <ErrorBanner message={erreur} />
        <div className="grid grid-cols-3 gap-3">
          <div className="col-span-2">
            <Field label="Titre *">
              <Input value={form.titre} onChange={(e) => setForm({ ...form, titre: e.target.value })} required maxLength={200} />
            </Field>
          </div>
          <Field label="Version">
            <Input value={form.version} onChange={(e) => setForm({ ...form, version: e.target.value })} maxLength={20} />
          </Field>
        </div>
        <Field label="Description">
          <Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 items-end gap-3">
          <Field label="Date d'application">
            <Input type="date" value={form.date_application} onChange={(e) => setForm({ ...form, date_application: e.target.value })} />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.obligatoire} onChange={(e) => setForm({ ...form, obligatoire: e.target.checked })} />
            Acceptation obligatoire
          </label>
        </div>
        <ChoixSis siIds={form.si_ids} onChange={(si_ids) => setForm({ ...form, si_ids })} />
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">{initial ? "Enregistrer" : "Créer"}</Button>
        </div>
      </form>
    </Modal>
  );
}

function DetailCharte({ charte, onClose, onModifie, onSupprime }: {
  charte: Charte;
  onClose: () => void;
  onModifie: (c: Charte) => void;
  onSupprime: (c: Charte) => void;
}) {
  const [acceptations, setAcceptations] = useState<CharteAcceptation[] | null>(null);
  const [manquantes, setManquantes] = useState<{ id: number; nom: string; email: string }[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const fichierRef = useRef<HTMLInputElement>(null);

  const charger = useCallback(() => {
    setErreur(null);
    Promise.all([
      api.get<CharteAcceptation[]>(`/rgpd/chartes/${charte.id}/acceptations`),
      api.get<{ id: number; nom: string; email: string }[]>(`/rgpd/chartes/${charte.id}/manquantes`),
    ])
      .then(([a, m]) => { setAcceptations(a); setManquantes(m); })
      .catch((e) => setErreur(e instanceof Error ? e.message : "Erreur"));
  }, [charte.id]);

  useEffect(charger, [charger]);

  async function envoyerFichier(f: File | undefined) {
    if (!f) return;
    setErreur(null);
    setMessage(null);
    try {
      const data = new FormData();
      data.append("fichier", f);
      await api.post(`/rgpd/chartes/${charte.id}/document`, data, true);
      setMessage("Fichier déposé dans la GED (catégorie Chartes).");
      onModifie(charte);
      charger();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur d'envoi");
    } finally {
      if (fichierRef.current) fichierRef.current.value = "";
    }
  }

  async function accepter() {
    setErreur(null);
    try {
      await api.post(`/rgpd/chartes/${charte.id}/accepter`);
      setMessage("Charte acceptée.");
      charger();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function supprimer() {
    if (!confirm(`Supprimer la charte « ${charte.titre} » v${charte.version} ?`)) return;
    try {
      await api.del(`/rgpd/chartes/${charte.id}`);
      onSupprime(charte);
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open title={`Charte — ${charte.titre} v${charte.version}`} onClose={onClose} wide>
      <div className="space-y-4">
        <ErrorBanner message={erreur} />
        {message && <div className="rounded border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{message}</div>}
        <div className="flex flex-wrap items-center gap-2 text-sm">
          {charte.obligatoire ? <Badge className="bg-red-100 text-red-700">Acceptation obligatoire</Badge> : <Badge className="bg-slate-100 text-slate-600">Facultative</Badge>}
          {charte.date_application && <span className="text-slate-600">Applicable depuis le {dateFr(charte.date_application)}</span>}
          {charte.document_titre && <span className="text-slate-600">📄 {charte.document_titre}</span>}
        </div>
        {charte.description && <p className="whitespace-pre-wrap text-sm text-slate-600">{charte.description}</p>}
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => onModifie(charte)}>✎ Modifier</Button>
          <Button onClick={accepter}>✔ J'accepte cette charte</Button>
          <input ref={fichierRef} type="file" className="hidden" onChange={(e) => envoyerFichier(e.target.files?.[0])} />
          <Button variant="secondary" onClick={() => fichierRef.current?.click()}>📎 Déposer le fichier</Button>
          <Button variant="danger" onClick={supprimer}>✕ Supprimer</Button>
        </div>

        <Card title={`Acceptations (${acceptations?.length ?? "…"})`}>
          {!acceptations ? <Spinner /> : acceptations.length === 0 ? (
            <p className="text-sm text-slate-500">Aucune acceptation enregistrée.</p>
          ) : (
            <ul className="text-sm">
              {acceptations.map((a) => (
                <li key={a.id} className="border-b py-1.5 last:border-0">
                  ✔ {a.utilisateur_nom ?? `Utilisateur #${a.utilisateur_id}`} — <span className="text-xs text-slate-500">{dateFr(a.accepte_le.slice(0, 10))}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {manquantes && manquantes.length > 0 && (
          <Card title={`N'ayant pas encore accepté (${manquantes.length})`}>
            <ul className="text-sm">
              {manquantes.map((u) => (
                <li key={u.id} className="border-b py-1.5 last:border-0">✗ {u.nom} <span className="text-xs text-slate-400">({u.email})</span></li>
              ))}
            </ul>
          </Card>
        )}
      </div>
    </Modal>
  );
}

// =================================================================== Page

export default function Rgpd() {
  const [onglet, setOnglet] = useState<"aipd" | "autorisations" | "chartes">("aipd");
  const [aipds, setAipds] = useState<Aipd[] | null>(null);
  const [autorisations, setAutorisations] = useState<Autorisation[] | null>(null);
  const [chartes, setChartes] = useState<Charte[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [filtreStatut, setFiltreStatut] = useState("");
  const [aipdOuverte, setAipdOuverte] = useState(false);
  const [aipdEditee, setAipdEditee] = useState<Aipd | null>(null);
  const [aipdDetail, setAipdDetail] = useState<Aipd | null>(null);
  const [autorisationOuverte, setAutorisationOuverte] = useState(false);
  const [autorisationDetail, setAutorisationDetail] = useState<Autorisation | null>(null);
  const [charteOuverte, setCharteOuverte] = useState(false);
  const [charteEditee, setCharteEditee] = useState<Charte | null>(null);
  const [charteDetail, setCharteDetail] = useState<Charte | null>(null);

  const charger = useCallback(() => {
    setErreur(null);
    Promise.all([
      api.get<Aipd[]>("/rgpd/aipds").then(setAipds),
      api.get<Autorisation[]>("/rgpd/autorisations").then(setAutorisations),
      api.get<Charte[]>("/rgpd/chartes").then(setChartes),
    ]).catch((e) => setErreur(e instanceof Error ? e.message : "Erreur"));
  }, []);

  useEffect(charger, [charger]);

  async function rafraichirAipd(id: number) {
    try {
      const a = await api.get<Aipd>(`/rgpd/aipds/${id}`);
      setAipdDetail(a);
    } catch {
      setAipdDetail(null);
    }
    charger();
  }

  async function rafraichirAutorisation(id: number) {
    try {
      const a = await api.get<Autorisation>(`/rgpd/autorisations/${id}`);
      setAutorisationDetail(a);
    } catch {
      setAutorisationDetail(null);
    }
    charger();
  }

  async function rafraichirCharte(id: number) {
    try {
      const c = await api.get<Charte>(`/rgpd/chartes/${id}`);
      setCharteDetail(c);
    } catch {
      setCharteDetail(null);
    }
    charger();
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="RGPD"
        subtitle="AIPD, autorisations spécifiques et chartes — protection des données personnelles"
        actions={
          <Select value={onglet} onChange={(e) => setOnglet(e.target.value as typeof onglet)} className="w-56">
            <option value="aipd">AIPD</option>
            <option value="autorisations">Autorisations spécifiques</option>
            <option value="chartes">Chartes</option>
          </Select>
        }
      />
      <ErrorBanner message={erreur} />

      {onglet === "aipd" && (
        <Card
          title={`Analyses d'impact (${aipds?.length ?? "…"})`}
          actions={<Button size="sm" onClick={() => { setAipdEditee(null); setAipdOuverte(true); }}>+ Nouvelle AIPD</Button>}
        >
          {!aipds ? <Spinner /> : aipds.length === 0 ? (
            <p className="text-sm text-slate-500">Aucune AIPD. Créez une analyse d'impact pour un traitement à risque (RGPD art. 35).</p>
          ) : (
            <DataTable
              columns={[
                { key: "titre", header: "Titre", render: (a: Aipd) => <span className="font-medium">{a.titre}</span> },
                { key: "traitement", header: "Traitement", render: (a: Aipd) => a.traitement ?? "—" },
                { key: "statut", header: "Statut", render: (a: Aipd) => <BadgeStatut statut={a.statut} /> },
                { key: "risques", header: "Risques", render: (a: Aipd) => String(a.nb_risques) },
                { key: "crit", header: "Criticité max", render: (a: Aipd) => String(a.criticite_max) },
                { key: "residuel", header: "Résiduel", render: (a: Aipd) => (a.risque_residuel ? libelle(a.risque_residuel) : "—") },
                { key: "resp", header: "Responsable", render: (a: Aipd) => a.responsable_nom ?? "—" },
              ]}
              rows={aipds}
              keyOf={(a) => a.id}
              onRowClick={setAipdDetail}
            />
          )}
        </Card>
      )}

      {onglet === "autorisations" && (
        <Card
          title={`Autorisations spécifiques (${autorisations?.length ?? "…"})`}
          actions={<Button size="sm" onClick={() => setAutorisationOuverte(true)}>+ Nouvelle autorisation</Button>}
        >
          {!autorisations ? <Spinner /> : autorisations.length === 0 ? (
            <p className="text-sm text-slate-500">
              Aucune autorisation. Soumettez à validation les usages spécifiques : IA, accès répertoires, serveurs, applications…
            </p>
          ) : (
            <DataTable
              columns={[
                { key: "titre", header: "Titre", render: (a: Autorisation) => <span className="font-medium">{a.titre}</span> },
                { key: "type", header: "Type", render: (a: Autorisation) => libelle(a.type) },
                { key: "benef", header: "Bénéficiaire", render: (a: Autorisation) => a.beneficiaire ?? "—" },
                { key: "statut", header: "Statut", render: (a: Autorisation) => <BadgeStatut statut={a.statut} /> },
                { key: "etapes", header: "Étapes", render: (a: Autorisation) => `${a.etapes.filter((e) => e.statut === "valide").length}/${a.etapes.length}` },
                { key: "exp", header: "Expiration", render: (a: Autorisation) => (a.date_expiration ? dateFr(a.date_expiration) : "—") },
              ]}
              rows={autorisations}
              keyOf={(a) => a.id}
              onRowClick={setAutorisationDetail}
            />
          )}
        </Card>
      )}

      {onglet === "chartes" && (
        <Card
          title={`Chartes (${chartes?.length ?? "…"})`}
          actions={<Button size="sm" onClick={() => { setCharteEditee(null); setCharteOuverte(true); }}>+ Nouvelle charte</Button>}
        >
          {!chartes ? <Spinner /> : chartes.length === 0 ? (
            <p className="text-sm text-slate-500">Aucune charte (charte informatique, charte IA, charte RGPD…).</p>
          ) : (
            <DataTable
              columns={[
                { key: "titre", header: "Titre", render: (c: Charte) => <span className="font-medium">{c.titre}</span> },
                { key: "version", header: "Version", render: (c: Charte) => c.version },
                { key: "obl", header: "Obligatoire", render: (c: Charte) => (c.obligatoire ? <Badge className="bg-red-100 text-red-700">Obligatoire</Badge> : <Badge className="bg-slate-100 text-slate-600">Facultative</Badge>) },
                { key: "app", header: "Application", render: (c: Charte) => (c.date_application ? dateFr(c.date_application) : "—") },
                { key: "acc", header: "Acceptations", render: (c: Charte) => String(c.nb_acceptations) },
                { key: "doc", header: "Fichier GED", render: (c: Charte) => c.document_titre ?? "—" },
              ]}
              rows={chartes}
              keyOf={(c) => c.id}
              onRowClick={setCharteDetail}
            />
          )}
        </Card>
      )}

      <FormulaireAipd
        open={aipdOuverte}
        onClose={() => setAipdOuverte(false)}
        initial={aipdEditee}
        onEnregistre={() => { charger(); if (aipdEditee) rafraichirAipd(aipdEditee.id); }}
      />
      {aipdDetail && (
        <DetailAipd
          aipd={aipdDetail}
          onClose={() => setAipdDetail(null)}
          onModifie={(a) => { setAipdEditee(a); setAipdOuverte(true); }}
          onSupprime={() => charger()}
        />
      )}

      <FormulaireAutorisation
        open={autorisationOuverte}
        onClose={() => setAutorisationOuverte(false)}
        onEnregistre={charger}
      />
      {autorisationDetail && (
        <DetailAutorisation
          key={autorisationDetail.statut + autorisationDetail.etapes.map((e) => e.statut).join()}
          autorisation={autorisationDetail}
          onClose={() => setAutorisationDetail(null)}
          onModifie={() => rafraichirAutorisation(autorisationDetail.id)}
        />
      )}

      <FormulaireCharte
        open={charteOuverte}
        onClose={() => setCharteOuverte(false)}
        initial={charteEditee}
        onEnregistre={() => { charger(); if (charteEditee) rafraichirCharte(charteEditee.id); }}
      />
      {charteDetail && (
        <DetailCharte
          charte={charteDetail}
          onClose={() => setCharteDetail(null)}
          onModifie={(c) => { setCharteEditee(c); setCharteOuverte(true); }}
          onSupprime={() => charger()}
        />
      )}
    </div>
  );
}
