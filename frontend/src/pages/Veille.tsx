import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import Rattachements from "@/components/Rattachements";
import { api } from "@/lib/api";
import { CLASSE_STATUT_CVE, STATUTS_CVE, dateFr, libelle } from "@/lib/format";
import type { Cve, ResultatImport } from "@/lib/types";
import { useSis, siQuery } from "@/hooks/useSis";

interface Affectable {
  id: number;
  nom_complet: string;
  email: string;
}

const VIDE = { reference: "", titre: "", description: "", score: "", cve_ids: "", lien: "", notes: "" };

export default function Veille() {
  const { siActif } = useSis();
  const [cves, setCves] = useState<Cve[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [filtres, setFiltres] = useState({ statut: "", q: "" });
  const [detail, setDetail] = useState<Cve | null>(null);
  const [creation, setCreation] = useState(false);
  const [formCreation, setFormCreation] = useState(VIDE);
  const [importFluxEnCours, setImportFluxEnCours] = useState(false);
  const fichierRef = useRef<HTMLInputElement>(null);
  const [affectables, setAffectables] = useState<Affectable[]>([]);
  const [tri, setTri] = useState<{ cle: string; direction: "asc" | "desc" }>({ cle: "date_publication", direction: "desc" });

  const charger = useCallback(() => {
    const extra: Record<string, string> = {};
    if (filtres.statut) extra.statut = filtres.statut;
    if (filtres.q.trim()) extra.q = filtres.q.trim();
    setErreur(null);
    api
      .get<Cve[]>(`/cves${siQuery(siActif, extra)}`)
      .then(setCves)
      .catch((e) => setErreur(e instanceof Error ? e.message : "Erreur"));
  }, [siActif, filtres]);

  useEffect(charger, [charger]);
  useEffect(() => {
    api
      .get<Affectable[]>("/projets/utilisateurs-affectables")
      .then(setAffectables)
      .catch(() => setAffectables([]));
  }, []);

  const cvesTriees = useMemo(() => {
    if (!cves) return null;
    const dir = tri.direction === "asc" ? 1 : -1;
    return [...cves].sort((a, b) => {
      const va = (a[tri.cle as keyof Cve] ?? "") as string | number;
      const vb = (b[tri.cle as keyof Cve] ?? "") as string | number;
      return va < vb ? -dir : va > vb ? dir : 0;
    });
  }, [cves, tri]);

  function basculerTri(cle: string) {
    setTri((t) => (t.cle === cle ? { cle, direction: t.direction === "asc" ? "desc" : "asc" } : { cle, direction: "asc" }));
  }

  async function importerFlux() {
    setImportFluxEnCours(true);
    setErreur(null);
    setMessage(null);
    try {
      const r = await api.post<ResultatImport>("/cves/importer-flux", {});
      setMessage(`Flux CERT-FR : ${r.importes} nouveau(x) bulletin(s) importé(s), ${r.ignores} déjà connu(s).`);
      charger();
      if (r.importes > 0) pollerScores();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur d'import");
    } finally {
      setImportFluxEnCours(false);
    }
  }

  /** Les scores CVSS sont complétés en arrière-plan (API NVD) : rafraîchit
   *  périodiquement la liste pendant une minute pour les afficher au fil de l'eau. */
  function pollerScores() {
    let appels = 0;
    const minuteur = setInterval(() => {
      charger();
      if (++appels >= 12) clearInterval(minuteur);
    }, 5000);
  }

  async function completerScores() {
    setErreur(null);
    setMessage(null);
    try {
      const r = await api.post<{ cibles: number }>("/cves/completer-scores", {});
      if (r.cibles === 0) {
        setMessage("Tous les bulletins ont déjà leur score CVSS.");
      } else {
        setMessage(`Complétion des scores CVSS lancée pour ${r.cibles} bulletin(s) — ils apparaissent dans quelques instants (API NVD).`);
        pollerScores();
      }
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function importerFichier(fichier: File) {
    setErreur(null);
    setMessage(null);
    const donnees = new FormData();
    donnees.append("fichier", fichier);
    try {
      const r = await api.post<ResultatImport>("/cves/importer-fichier", donnees, true);
      setMessage(`Fichier importé : ${r.importes} nouveau(x) bulletin(s), ${r.ignores} déjà connu(s).`);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur d'import");
    }
  }

  async function changerStatut(cve: Cve, statut: string) {
    try {
      await api.patch(`/cves/${cve.id}`, { statut, date_traitement: statut === "traite" ? new Date().toISOString().slice(0, 10) : undefined });
      if (detail?.id === cve.id) setDetail({ ...detail, statut, date_traitement: statut === "traite" ? new Date().toISOString().slice(0, 10) : detail.date_traitement });
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function enregistrerDetail() {
    if (!detail) return;
    try {
      const r = await api.patch<Cve>(`/cves/${detail.id}`, {
        notes: detail.notes,
        score: detail.score,
        responsable_id: detail.responsable_id,
        statut: detail.statut,
        date_traitement: detail.date_traitement,
      });
      setDetail(r);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function creer() {
    try {
      await api.post("/cves", {
        ...formCreation,
        reference: formCreation.reference || null,
        score: formCreation.score ? Number(formCreation.score) : null,
      });
      setCreation(false);
      setFormCreation(VIDE);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function supprimer(cve: Cve) {
    if (!window.confirm(`Supprimer le bulletin ${cve.reference} ?`)) return;
    try {
      await api.del(`/cves/${cve.id}`);
      setDetail(null);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  if (cves === null) return <Spinner />;
  const compte = STATUTS_CVE.map((s) => ({ s, n: cves.filter((c) => c.statut === s).length }));

  return (
    <div className="p-6">
      <PageHeader
        title="Veille CVE"
        subtitle="Vulnérabilités publiées par le CERT-FR : import du flux, qualification et traitement tracé"
        actions={
          <>
            <Button onClick={importerFlux} disabled={importFluxEnCours}>{importFluxEnCours ? "Import…" : "Importer le flux CERT-FR"}</Button>
            <Button variant="secondary" onClick={() => fichierRef.current?.click()}>Importer un fichier XML</Button>
            <Button variant="secondary" onClick={completerScores}>Compléter les scores</Button>
            <Button variant="secondary" onClick={() => setCreation(true)}>Bulletin manuel</Button>
            <input
              ref={fichierRef}
              type="file"
              accept=".xml,.rss,text/xml,application/xml,application/rss+xml"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) importerFichier(f);
                e.target.value = "";
              }}
            />
          </>
        }
      />

      <ErrorBanner message={erreur} />
      {message && <div className="mb-4 rounded-md bg-green-50 px-4 py-2 text-sm text-green-800">{message}</div>}

      <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
        {compte.map(({ s, n }) => (
          <button
            key={s}
            onClick={() => setFiltres((f) => ({ ...f, statut: f.statut === s ? "" : s }))}
            className={`rounded-full px-3 py-1 ${CLASSE_STATUT_CVE[s]} ${filtres.statut === s ? "ring-2 ring-slate-400" : ""}`}
          >
            {libelle(s)} : {n}
          </button>
        ))}
        <div className="ml-auto">
          <Input
            type="search"
            placeholder="Rechercher (référence, CVE, produit…)"
            value={filtres.q}
            onChange={(e) => setFiltres((f) => ({ ...f, q: e.target.value }))}
            className="w-72"
          />
        </div>
      </div>

      <Card>
        <DataTable<Cve>
          columns={[
            {
              key: "reference",
              header: "Référence",
              triable: true,
              render: (c) => (
                <div>
                  <div className="font-medium text-slate-800">{c.reference}</div>
                  <Badge className="mr-1">{libelle(c.type_avis)}</Badge>
                  {c.cve_ids && <span className="text-2xs text-slate-500">{c.cve_ids}</span>}
                </div>
              ),
            },
            {
              key: "titre",
              header: "Bulletin",
              triable: true,
              render: (c) => (
                <div className="max-w-md">
                  <div className="truncate">{c.titre}</div>
                  {c.lien && (
                    <a href={c.lien} target="_blank" rel="noreferrer" className="text-2xs text-blue-600 hover:underline" onClick={(e) => e.stopPropagation()}>
                      Voir sur cert.cyber.gouv.fr
                    </a>
                  )}
                </div>
              ),
            },
            { key: "date_publication", header: "Publié le", triable: true, render: (c) => dateFr(c.date_publication) },
            { key: "score", header: "Score CVSS", triable: true, render: (c) => (c.score != null ? <Badge>{c.score.toFixed(1)}</Badge> : "—") },
            {
              key: "statut",
              header: "Statut",
              triable: true,
              render: (c) => <Badge className={CLASSE_STATUT_CVE[c.statut] ?? ""}>{libelle(c.statut)}</Badge>,
            },
          ]}
          rows={cvesTriees ?? []}
          keyOf={(c) => c.id}
          onRowClick={setDetail}
          tri={tri.cle}
          direction={tri.direction}
          onTri={basculerTri}
        />
      </Card>

      <Modal open={creation} title="Nouveau bulletin manuel" onClose={() => setCreation(false)}>
        <div className="space-y-3">
          <Field label="Référence (CVE-2026-… ou CERTFR-…, optionnel)">
            <Input value={formCreation.reference} onChange={(e) => setFormCreation({ ...formCreation, reference: e.target.value })} />
          </Field>
          <Field label="Titre *">
            <Input value={formCreation.titre} onChange={(e) => setFormCreation({ ...formCreation, titre: e.target.value })} />
          </Field>
          <Field label="Identifiants CVE (séparés par des espaces)">
            <Input value={formCreation.cve_ids} onChange={(e) => setFormCreation({ ...formCreation, cve_ids: e.target.value })} />
          </Field>
          <Field label="Score CVSS (0-10)">
            <Input type="number" min={0} max={10} step={0.1} value={formCreation.score} onChange={(e) => setFormCreation({ ...formCreation, score: e.target.value })} />
          </Field>
          <Field label="Lien">
            <Input value={formCreation.lien} onChange={(e) => setFormCreation({ ...formCreation, lien: e.target.value })} />
          </Field>
          <Field label="Description">
            <Textarea rows={3} value={formCreation.description} onChange={(e) => setFormCreation({ ...formCreation, description: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setCreation(false)}>Annuler</Button>
            <Button onClick={creer} disabled={!formCreation.titre.trim()}>Créer</Button>
          </div>
        </div>
      </Modal>

      <Modal open={!!detail} title={detail ? `${libelle(detail.type_avis)} — ${detail.reference}` : ""} onClose={() => setDetail(null)} wide>
        {detail && (
          <div className="space-y-4">
            <div>
              <div className="text-sm font-medium text-slate-800">{detail.titre}</div>
              <div className="mt-1 text-xs text-slate-500">
                Publié le {dateFr(detail.date_publication)} · Source : {detail.source}
                {detail.lien && (
                  <>
                    {" · "}
                    <a href={detail.lien} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline">bulletin officiel</a>
                  </>
                )}
              </div>
              {detail.description && <p className="mt-2 text-sm text-slate-600">{detail.description}</p>}
              {detail.cve_ids && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {detail.cve_ids.split(/\s+/).filter(Boolean).map((id) => (
                    <Badge key={id} className="bg-red-50 text-red-700">{id}</Badge>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-md bg-slate-50 p-3">
              <div className="mb-2 text-2xs font-semibold uppercase tracking-wide text-slate-500">Traitement</div>
              <div className="flex flex-wrap gap-2">
                {STATUTS_CVE.map((s) => (
                  <button
                    key={s}
                    onClick={() => changerStatut(detail, s)}
                    className={`rounded-full px-3 py-1 text-sm ${CLASSE_STATUT_CVE[s]} ${detail.statut === s ? "ring-2 ring-slate-500" : "opacity-60 hover:opacity-100"}`}
                  >
                    {libelle(s)}
                  </button>
                ))}
              </div>
              {detail.date_traitement && (
                <div className="mt-2 text-xs text-slate-500">Traité le {dateFr(detail.date_traitement)}</div>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <Field label="Score CVSS (0-10)">
                <Input
                  type="number"
                  min={0}
                  max={10}
                  step={0.1}
                  value={detail.score ?? ""}
                  onChange={(e) => setDetail({ ...detail, score: e.target.value === "" ? null : Number(e.target.value) })}
                />
              </Field>
              <Field label="Responsable">
                <Select
                  value={detail.responsable_id ?? ""}
                  onChange={(e) => setDetail({ ...detail, responsable_id: e.target.value === "" ? null : Number(e.target.value) })}
                >
                  <option value="">—</option>
                  {affectables.map((u) => (
                    <option key={u.id} value={u.id}>{u.nom_complet || u.email}</option>
                  ))}
                </Select>
              </Field>
            </div>
            <Field label="Notes d'analyse (périmètre impacté, décision, contexte…)">
              <Textarea rows={3} value={detail.notes ?? ""} onChange={(e) => setDetail({ ...detail, notes: e.target.value })} />
            </Field>
            <div className="flex items-center justify-between">
              <Button variant="danger" onClick={() => supprimer(detail)}>Supprimer</Button>
              <Button onClick={enregistrerDetail}>Enregistrer</Button>
            </div>

            <Rattachements objetType="cve" objetId={detail.id} origine="veille" siId={siActif} />
          </div>
        )}
      </Modal>
    </div>
  );
}
