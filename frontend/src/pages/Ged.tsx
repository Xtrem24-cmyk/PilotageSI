import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { api, downloadFile } from "@/lib/api";
import type { DocumentGed, DocumentVersion } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import { dateFr, libelle, octets } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

interface Categorie {
  id: number;
  nom: string;
  code: string | null;
  parent_id: number | null;
}

export default function Ged() {
  const { siActif } = useSis();
  const [documents, setDocuments] = useState<DocumentGed[] | null>(null);
  const [categories, setCategories] = useState<Categorie[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [recherche, setRecherche] = useState("");
  const [categorieId, setCategorieId] = useState("");
  const [creation, setCreation] = useState(false);
  const [detail, setDetail] = useState<DocumentGed | null>(null);
  const [ouvertes, setOuvertes] = useState<Record<string, boolean>>({});
  const [dossier, setDossier] = useState<{ catId: number | 0; projet: string | null } | null>(null);

  const basculer = (cle: string) => setOuvertes((o) => ({ ...o, [cle]: !o[cle] }));

  function selectionnerCategorie(catId: number | 0) {
    setDossier((d) => (d && d.catId === catId && d.projet == null ? null : { catId, projet: null }));
  }

  function selectionnerProjet(catId: number | 0, projet: string) {
    setDossier((d) => (d && d.catId === catId && d.projet === projet ? null : { catId, projet }));
  }

  const charger = useCallback(() => {
    setErreur(null);
    const extra: Record<string, string> = {};
    if (categorieId) extra.categorie_id = categorieId;
    const promesse = recherche.trim().length >= 2
      ? api.get<DocumentGed[]>(`/ged/recherche?q=${encodeURIComponent(recherche.trim())}`)
      : api.get<DocumentGed[]>(`/ged${siQuery(siActif, extra)}`);
    promesse.then(setDocuments).catch((e) => setErreur(e.message));
    api.get<Categorie[]>("/ged/categories").then(setCategories).catch(() => setCategories([]));
  }, [siActif, categorieId, recherche]);

  useEffect(charger, [charger]);

  const nomCategorie = (id: number | null) => categories.find((c) => c.id === id)?.nom ?? "—";

  // Arborescence : catégorie → (projet si rattachement) → documents
  const arbre = useMemo(() => {
    const parCat = new Map<number | 0, DocumentGed[]>();
    for (const d of documents ?? []) {
      const cle = d.categorie_id ?? 0;
      if (!parCat.has(cle)) parCat.set(cle, []);
      parCat.get(cle)!.push(d);
    }
    return [...parCat.entries()].map(([catId, docs]) => {
      const nom = catId === 0 ? "Sans catégorie" : nomCategorie(catId);
      const parProjet = new Map<string, DocumentGed[]>();
      for (const d of docs) {
        const cle = d.projet_titre ?? "";
        if (!parProjet.has(cle)) parProjet.set(cle, []);
        parProjet.get(cle)!.push(d);
      }
      const groupes = [...parProjet.entries()];
      return { catId, nom, docs, groupes };
    }).sort((a, b) => a.nom.localeCompare(b.nom));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [documents, categories]);

  // Liste de droite filtrée par le dossier sélectionné dans l'arborescence
  const documentsAffiches = dossier
    ? (documents ?? []).filter(
        (d) => (d.categorie_id ?? 0) === dossier.catId && (dossier.projet == null || d.projet_titre === dossier.projet),
      )
    : documents;

  const feuilles = (docs: DocumentGed[]) => (
    <div className="space-y-0.5">
      {docs.map((d) => (
        <button
          key={d.id}
          className="block w-full truncate rounded px-1.5 py-0.5 text-left text-xs text-slate-600 hover:bg-slate-50 hover:text-primary"
          title={d.titre}
          onClick={() => setDetail(d)}
        >
          📄 {d.titre}
        </button>
      ))}
    </div>
  );

  const colonnes = [
    { key: "titre", header: "Document", render: (d: DocumentGed) => (
      <button className="font-medium text-primary hover:underline" onClick={() => setDetail(d)}>{d.titre}</button>
    ) },
    { key: "cat", header: "Catégorie", render: (d: DocumentGed) => <Badge>{nomCategorie(d.categorie_id)}</Badge> },
    { key: "version", header: "Version", render: (d: DocumentGed) => `v${d.version_courante}` },
    { key: "statut", header: "Statut", render: (d: DocumentGed) => <Badge>{libelle(d.statut)}</Badge> },
    { key: "rattachement", header: "Rattachement", render: (d: DocumentGed) => d.projet_titre ? <span className="text-2xs">📁 {d.projet_titre}</span> : <span className="text-2xs text-slate-300">—</span> },
    { key: "si", header: "SI", render: (d: DocumentGed) => <span className="text-2xs">{d.si_ids.join(", ") || "—"}</span> },
  ];

  return (
    <div>
      <PageHeader
        title="Gestion électronique des documents"
        subtitle="Versionning, historique, recherche plein texte et catégorisation automatique"
        actions={<Button onClick={() => setCreation(true)}>+ Nouveau document</Button>}
      />
      <ErrorBanner message={erreur} />
      <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
        <Card title="Arborescence">
          <button
            className={`mb-1 flex w-full items-center gap-1.5 rounded px-1.5 py-1 text-left text-sm font-medium hover:bg-slate-50 ${dossier == null ? "bg-primary/10" : ""}`}
            onClick={() => {
              setDossier(null);
              setCategorieId("");
              setRecherche("");
            }}
          >
            🗂 Tous les documents
          </button>
          {arbre.length === 0 && <p className="text-sm text-slate-400">Aucun document.</p>}
          <div className="space-y-1">
            {arbre.map((g) => {
              const cleCat = `cat-${g.catId}`;
              const ouverteCat = ouvertes[cleCat] ?? false;
              return (
                <div key={cleCat}>
                  <button
                    className={`flex w-full items-center gap-1.5 rounded px-1.5 py-1 text-left text-sm font-medium hover:bg-slate-50 ${dossier?.catId === g.catId && dossier?.projet == null ? "bg-primary/10" : ""}`}
                    onClick={() => {
                      basculer(cleCat);
                      selectionnerCategorie(g.catId);
                    }}
                  >
                    <span className="text-2xs text-slate-400">{ouverteCat ? "▾" : "▸"}</span>
                    <span>📁 {g.nom}</span>
                    <span className="ml-auto text-2xs text-slate-400">{g.docs.length}</span>
                  </button>
                  {ouverteCat && (
                    <div className="ml-4 border-l border-slate-200 pl-2">
                      {g.groupes.map(([projet, docs]) => {
                        const cleProjet = `${cleCat}::${projet}`;
                        const aDesGroupes = projet !== "";
                        const ouverteProjet = ouvertes[cleProjet] ?? (!aDesGroupes);
                        return (
                          <div key={cleProjet}>
                            {aDesGroupes ? (
                              <>
                                <button
                                  className={`flex w-full items-center gap-1.5 rounded px-1.5 py-1 text-left text-xs font-medium text-slate-600 hover:bg-slate-50 ${dossier?.catId === g.catId && dossier?.projet === projet ? "bg-primary/10" : ""}`}
                                  onClick={() => {
                                    basculer(cleProjet);
                                    selectionnerProjet(g.catId, projet);
                                  }}
                                >
                                  <span className="text-2xs text-slate-400">{ouverteProjet ? "▾" : "▸"}</span>
                                  <span>📁 {projet}</span>
                                  <span className="ml-auto text-2xs text-slate-400">{docs.length}</span>
                                </button>
                                {ouverteProjet && <div className="ml-3 border-l border-slate-200 pl-2">{feuilles(docs)}</div>}
                              </>
                            ) : (
                              feuilles(docs)
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </Card>
        <div>
          {dossier && (
            <div className="mb-2 flex items-center gap-2 text-sm">
              <span className="rounded-md border border-border bg-slate-50 px-2 py-1">
                📁 {dossier.projet != null ? dossier.projet : (dossier.catId === 0 ? "Sans catégorie" : nomCategorie(dossier.catId))}
              </span>
              <button className="text-2xs text-slate-400 hover:text-primary" onClick={() => setDossier(null)}>✕ Retirer le filtre</button>
            </div>
          )}
          <Card className="mb-4">
            <div className="flex flex-wrap items-end gap-3">
              <Field label="Recherche plein texte">
                <Input
                  value={recherche}
                  onChange={(e) => setRecherche(e.target.value)}
                  placeholder="Mot-clé (titre, description, nom de fichier)…"
                  className="w-72"
                />
              </Field>
              <Field label="Catégorie">
                <Select value={categorieId} onChange={(e) => setCategorieId(e.target.value)} className="w-56">
                  <option value="">Toutes</option>
                  {categories.map((c) => <option key={c.id} value={c.id}>{c.nom}</option>)}
                </Select>
              </Field>
              <span className="pb-2 text-2xs text-slate-400">{documentsAffiches?.length ?? 0} document(s)</span>
            </div>
          </Card>
          <Card>
            {documentsAffiches == null ? <Spinner /> : <DataTable columns={colonnes} rows={documentsAffiches} keyOf={(d) => d.id} />}
          </Card>
        </div>
      </div>
      <FormulaireDocument open={creation} categories={categories} onClose={() => setCreation(false)} onEnregistre={charger} />
      <DetailDocument document={detail} onClose={() => setDetail(null)} onEnregistre={charger} />
    </div>
  );
}

function FormulaireDocument({ open, categories, onClose, onEnregistre }: {
  open: boolean;
  categories: Categorie[];
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const { sis } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ titre: "", description: "", categorie_id: "", si_principal_id: "" });

  useEffect(() => {
    if (open) {
      setForm({ titre: "", description: "", categorie_id: "", si_principal_id: "" });
      setErreur(null);
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      await api.post("/ged", {
        titre: form.titre,
        description: form.description || null,
        categorie_id: form.categorie_id ? Number(form.categorie_id) : null,
        si_principal_id: form.si_principal_id ? Number(form.si_principal_id) : null,
      });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Nouveau document" onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Titre"><Input value={form.titre} onChange={(e) => setForm({ ...form, titre: e.target.value })} required maxLength={300} /></Field>
        <Field label="Description"><Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Catégorie">
            <Select value={form.categorie_id} onChange={(e) => setForm({ ...form, categorie_id: e.target.value })}>
              <option value="">—</option>
              {categories.map((c) => <option key={c.id} value={c.id}>{c.nom}</option>)}
            </Select>
          </Field>
          <Field label="SI principal">
            <Select value={form.si_principal_id} onChange={(e) => setForm({ ...form, si_principal_id: e.target.value })}>
              <option value="">—</option>
              {sis.map((s) => <option key={s.id} value={s.id}>{s.nom}</option>)}
            </Select>
          </Field>
        </div>
        <p className="text-2xs text-slate-400">Le fichier est déposé ensuite via « Déposer une version ».</p>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Créer</Button>
        </div>
      </form>
    </Modal>
  );
}

function DetailDocument({ document, onClose, onEnregistre }: {
  document: DocumentGed | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [versions, setVersions] = useState<DocumentVersion[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [fichier, setFichier] = useState<File | null>(null);
  const [commentaire, setCommentaire] = useState("");

  const chargerVersions = useCallback(() => {
    if (!document) return;
    api.get<DocumentVersion[]>(`/ged/${document.id}/versions`).then(setVersions).catch(() => setVersions([]));
  }, [document]);

  useEffect(() => {
    if (document) {
      setFichier(null);
      setCommentaire("");
      setErreur(null);
      chargerVersions();
    }
  }, [document, chargerVersions]);

  async function deposer(e: FormEvent) {
    e.preventDefault();
    if (!document || !fichier) return;
    setErreur(null);
    const data = new FormData();
    data.append("fichier", fichier);
    if (commentaire) data.append("commentaire", commentaire);
    try {
      await api.post(`/ged/${document.id}/versions`, data, true);
      setFichier(null);
      setCommentaire("");
      chargerVersions();
      onEnregistre();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function archiver() {
    if (!document) return;
    try {
      await api.patch(`/ged/${document.id}`, { statut: "archive" });
      onEnregistre();
      onClose();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function supprimer() {
    if (!document || !window.confirm(`Marquer « ${document.titre} » comme supprimé ?`)) return;
    try {
      await api.del(`/ged/${document.id}`);
      onEnregistre();
      onClose();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  return (
    <Modal open={document != null} title={document?.titre ?? ""} onClose={onClose} wide>
      <ErrorBanner message={erreur} />
      {document && (
        <>
          <div className="mb-4 flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" onClick={archiver}>Archiver</Button>
            <Button size="sm" variant="danger" onClick={supprimer}>Supprimer</Button>
          </div>
          <h4 className="mb-2 font-semibold">Versions</h4>
          <table className="mb-4 w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-xs uppercase text-slate-500">
                <th className="px-2 py-1">N°</th>
                <th className="px-2 py-1">Fichier</th>
                <th className="px-2 py-1">Taille</th>
                <th className="px-2 py-1">Date</th>
                <th className="px-2 py-1">Commentaire</th>
                <th className="px-2 py-1">SHA-256</th>
                <th className="px-2 py-1"></th>
              </tr>
            </thead>
            <tbody>
              {versions.length === 0 && <tr><td colSpan={7} className="py-3 text-center text-slate-400">Aucune version déposée</td></tr>}
              {versions.map((v) => (
                <tr key={v.id} className="border-b border-slate-100">
                  <td className="px-2 py-1.5 font-semibold">v{v.numero}</td>
                  <td className="px-2 py-1.5">{v.nom_original}</td>
                  <td className="px-2 py-1.5">{octets(v.taille_octets)}</td>
                  <td className="px-2 py-1.5">{dateFr(v.date_version)}</td>
                  <td className="px-2 py-1.5">{v.commentaire ?? "—"}</td>
                  <td className="px-2 py-1.5 font-mono text-2xs text-slate-400">{v.sha256.slice(0, 12)}…</td>
                  <td className="px-2 py-1.5 text-right">
                    <Button size="sm" variant="secondary" onClick={() => downloadFile(`/ged/versions/${v.id}/telecharger`)}>Télécharger</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <form onSubmit={deposer} className="space-y-3 rounded-md border border-border p-3">
            <h4 className="font-semibold">Déposer une nouvelle version</h4>
            <Field label="Fichier"><Input type="file" onChange={(e) => setFichier(e.target.files?.[0] ?? null)} required /></Field>
            <Field label="Commentaire de version"><Input value={commentaire} onChange={(e) => setCommentaire(e.target.value)} placeholder="Ex. : relecture DPO, validation CIL…" /></Field>
            <div className="text-right">
              <Button type="submit" size="sm" disabled={!fichier}>Déposer</Button>
            </div>
          </form>
        </>
      )}
    </Modal>
  );
}
