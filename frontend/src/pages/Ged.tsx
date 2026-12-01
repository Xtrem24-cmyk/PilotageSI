import { useCallback, useEffect, useState } from "react";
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

  const colonnes = [
    { key: "titre", header: "Document", render: (d: DocumentGed) => (
      <button className="font-medium text-primary hover:underline" onClick={() => setDetail(d)}>{d.titre}</button>
    ) },
    { key: "cat", header: "Catégorie", render: (d: DocumentGed) => <Badge>{nomCategorie(d.categorie_id)}</Badge> },
    { key: "version", header: "Version", render: (d: DocumentGed) => `v${d.version_courante}` },
    { key: "statut", header: "Statut", render: (d: DocumentGed) => <Badge>{libelle(d.statut)}</Badge> },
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
          <span className="pb-2 text-2xs text-slate-400">{documents?.length ?? 0} document(s)</span>
        </div>
      </Card>
      <Card>
        {documents == null ? <Spinner /> : <DataTable columns={colonnes} rows={documents} keyOf={(d) => d.id} />}
      </Card>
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
