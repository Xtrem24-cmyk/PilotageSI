import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import {
  Background, Controls, MiniMap, ReactFlow, type Edge, type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { api } from "@/lib/api";
import type { Application, Equipement, Flux } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner } from "@/components/ui";
import { useSis, siQuery } from "@/hooks/useSis";

const COULEURS_TYPE: Record<string, string> = {
  serveur: "#0e7490",
  switch: "#0284c7",
  firewall: "#dc2626",
  poste: "#64748b",
  vpn: "#7c3aed",
  imprimante: "#94a3b8",
  autre: "#475569",
};

export default function Cartographie() {
  const { siActif } = useSis();
  const [applications, setApplications] = useState<Application[]>([]);
  const [equipements, setEquipements] = useState<Equipement[]>([]);
  const [flux, setFlux] = useState<Flux[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [chargement, setChargement] = useState(true);
  const [onglet, setOnglet] = useState<"graphe" | "applications" | "equipements" | "flux">("graphe");
  const [creation, setCreation] = useState<null | "application" | "equipement" | "flux">(null);

  const charger = useCallback(() => {
    setErreur(null);
    setChargement(true);
    Promise.all([
      api.get<Application[]>(`/cartographie/applications${siQuery(siActif)}`),
      api.get<Equipement[]>(`/cartographie/equipements${siQuery(siActif)}`),
      api.get<Flux[]>(`/cartographie/flux${siQuery(siActif)}`),
    ])
      .then(([a, e, f]) => {
        setApplications(a);
        setEquipements(e);
        setFlux(f);
      })
      .catch((e) => setErreur(e.message))
      .finally(() => setChargement(false));
  }, [siActif]);

  useEffect(charger, [charger]);

  const { noeuds, aretes } = useMemo(() => {
    const n: Node[] = [];
    const a: Edge[] = [];
    for (const app of applications) {
      n.push({
        id: `app-${app.id}`,
        type: "input",
        position: { x: (app.id % 5) * 220, y: 40 },
        data: { label: `${app.nom}${app.version ? `\nv${app.version}` : ""}` },
        style: { background: "#ecfeff", border: "2px solid #0e7490", borderRadius: 8, fontSize: 12, padding: 8, width: 180 },
      });
    }
    for (const eq of equipements) {
      const couleur = COULEURS_TYPE[eq.type_equipement] ?? COULEURS_TYPE.autre;
      n.push({
        id: `eq-${eq.id}`,
        position: { x: (eq.id % 6) * 200, y: 220 + (eq.id % 3) * 90 },
        data: { label: `${eq.nom}\n(${eq.type_equipement})` },
        style: { background: "#fff", border: `2px solid ${couleur}`, borderRadius: 8, fontSize: 12, padding: 8, width: 170 },
      });
    }
    for (const f of flux) {
      a.push({
        id: `flux-${f.id}`,
        source: `${f.source_type === "application" ? "app" : "eq"}-${f.source_id}`,
        target: `${f.destination_type === "application" ? "app" : "eq"}-${f.destination_id}`,
        label: `${f.protocole ?? ""}${f.port ? `:${f.port}` : ""}`,
        animated: true,
        style: { stroke: "#0e7490", fontSize: 10 },
        labelStyle: { fontSize: 10 },
      });
    }
    return { noeuds: n, aretes: a };
  }, [applications, equipements, flux]);

  return (
    <div>
      <PageHeader
        title="Cartographie du SI"
        subtitle="Applications, équipements, flux — vue graphique interactive et inventaires"
        actions={
          <div className="flex gap-2">
            <Select value={onglet} onChange={(e) => setOnglet(e.target.value as typeof onglet)} className="w-44">
              <option value="graphe">Vue graphe</option>
              <option value="applications">Applications</option>
              <option value="equipements">Équipements</option>
              <option value="flux">Flux</option>
            </Select>
            <Button onClick={() => setCreation(onglet === "applications" ? "application" : onglet === "equipements" ? "equipement" : onglet === "flux" ? "flux" : "equipement")}>
              + Ajouter
            </Button>
          </div>
        }
      />
      <ErrorBanner message={erreur} />
      {chargement ? (
        <Spinner />
      ) : onglet === "graphe" ? (
        <div className="h-[560px] rounded-lg border border-border bg-white">
          <ReactFlow nodes={noeuds} edges={aretes} fitView proOptions={{ hideAttribution: true }}>
            <Background />
            <Controls />
            <MiniMap pannable zoomable />
          </ReactFlow>
        </div>
      ) : onglet === "applications" ? (
        <Card title={`Applications — ${applications.length}`}>
          <DataTable
            columns={[
              { key: "nom", header: "Nom", render: (a: Application) => <span className="font-medium">{a.nom}</span> },
              { key: "editeur", header: "Éditeur", render: (a: Application) => a.editeur ?? "—" },
              { key: "version", header: "Version", render: (a: Application) => a.version ?? "—" },
              { key: "heb", header: "Hébergement", render: (a: Application) => a.hebergement ?? "—" },
              { key: "si", header: "SI", render: (a: Application) => <span className="text-2xs">{a.si_ids.join(", ") || "—"}</span> },
            ]}
            rows={applications}
            keyOf={(a) => a.id}
          />
        </Card>
      ) : onglet === "equipements" ? (
        <Card title={`Équipements — ${equipements.length}`}>
          <DataTable
            columns={[
              { key: "nom", header: "Nom", render: (e: Equipement) => <span className="font-medium">{e.nom}</span> },
              { key: "type", header: "Type", render: (e: Equipement) => <Badge>{e.type_equipement}</Badge> },
              { key: "ip", header: "Adresse IP", render: (e: Equipement) => e.adresse_ip ?? "—" },
              { key: "site", header: "Site", render: (e: Equipement) => e.site ?? "—" },
              { key: "si", header: "SI", render: (e: Equipement) => <span className="text-2xs">{e.si_ids.join(", ") || "—"}</span> },
            ]}
            rows={equipements}
            keyOf={(e) => e.id}
          />
        </Card>
      ) : (
        <Card title={`Flux — ${flux.length}`}>
          <DataTable
            columns={[
              { key: "src", header: "Source", render: (f: Flux) => `${f.source_type === "application" ? "App" : "Éq."} #${f.source_id}` },
              { key: "dst", header: "Destination", render: (f: Flux) => `${f.destination_type === "application" ? "App" : "Éq."} #${f.destination_id}` },
              { key: "proto", header: "Protocole", render: (f: Flux) => f.protocole ?? "—" },
              { key: "port", header: "Port", render: (f: Flux) => f.port ?? "—" },
              { key: "si", header: "SI", render: (f: Flux) => <span className="text-2xs">{f.si_ids.join(", ") || "—"}</span> },
            ]}
            rows={flux}
            keyOf={(f) => f.id}
          />
        </Card>
      )}
      <FormulaireCarto
        type={creation}
        applications={applications}
        equipements={equipements}
        onClose={() => setCreation(null)}
        onEnregistre={charger}
      />
    </div>
  );
}

function FormulaireCarto({ type, applications, equipements, onClose, onEnregistre }: {
  type: null | "application" | "equipement" | "flux";
  applications: Application[];
  equipements: Equipement[];
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const { sis } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState<Record<string, string>>({});
  const [siIds, setSiIds] = useState<number[]>([]);

  useEffect(() => {
    setForm({});
    setSiIds([]);
    setErreur(null);
  }, [type]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    if (!type) return;
    setErreur(null);
    try {
      if (type === "application") {
        await api.post("/cartographie/applications", {
          nom: form.nom, editeur: form.editeur || null, version: form.version || null,
          hebergement: form.hebergement || null, si_ids: siIds,
        });
      } else if (type === "equipement") {
        await api.post("/cartographie/equipements", {
          nom: form.nom, type_equipement: form.type_equipement || "autre",
          adresse_ip: form.adresse_ip || null, site: form.site || null, si_ids: siIds,
        });
      } else {
        await api.post("/cartographie/flux", {
          source_type: form.source_type, source_id: Number(form.source_id),
          destination_type: form.destination_type, destination_id: Number(form.destination_id),
          protocole: form.protocole || null, port: form.port || null, si_ids: siIds,
        });
      }
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  const titres: Record<string, string> = { application: "Nouvelle application", equipement: "Nouvel équipement", flux: "Nouveau flux" };

  return (
    <Modal open={type != null} title={type ? titres[type] : ""} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        {type === "application" && (
          <>
            <Field label="Nom"><Input value={form.nom ?? ""} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Éditeur"><Input value={form.editeur ?? ""} onChange={(e) => setForm({ ...form, editeur: e.target.value })} /></Field>
              <Field label="Version"><Input value={form.version ?? ""} onChange={(e) => setForm({ ...form, version: e.target.value })} /></Field>
            </div>
            <Field label="Hébergement">
              <Select value={form.hebergement ?? ""} onChange={(e) => setForm({ ...form, hebergement: e.target.value })}>
                <option value="">—</option>
                <option value="local">Local</option>
                <option value="hebergeur_sante">Hébergeur certifié HDS</option>
                <option value="cloud_public">Cloud public</option>
                <option value="editeur">Éditeur (SaaS)</option>
              </Select>
            </Field>
          </>
        )}
        {type === "equipement" && (
          <>
            <Field label="Nom"><Input value={form.nom ?? ""} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Type">
                <Select value={form.type_equipement ?? "serveur"} onChange={(e) => setForm({ ...form, type_equipement: e.target.value })}>
                  {["serveur", "switch", "firewall", "poste", "vpn", "imprimante", "autre"].map((t) => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Adresse IP"><Input value={form.adresse_ip ?? ""} onChange={(e) => setForm({ ...form, adresse_ip: e.target.value })} /></Field>
            </div>
            <Field label="Site"><Input value={form.site ?? ""} onChange={(e) => setForm({ ...form, site: e.target.value })} /></Field>
          </>
        )}
        {type === "flux" && (
          <div className="grid grid-cols-2 gap-3">
            <Field label="Source — type">
              <Select value={form.source_type ?? "equipement"} onChange={(e) => setForm({ ...form, source_type: e.target.value })}>
                <option value="equipement">Équipement</option>
                <option value="application">Application</option>
              </Select>
            </Field>
            <Field label="Source — objet">
              <Select value={form.source_id ?? ""} onChange={(e) => setForm({ ...form, source_id: e.target.value })} required>
                <option value="">—</option>
                {(form.source_type === "application" ? applications : equipements).map((o) => (
                  <option key={o.id} value={o.id}>{o.nom}</option>
                ))}
              </Select>
            </Field>
            <Field label="Destination — type">
              <Select value={form.destination_type ?? "equipement"} onChange={(e) => setForm({ ...form, destination_type: e.target.value })}>
                <option value="equipement">Équipement</option>
                <option value="application">Application</option>
              </Select>
            </Field>
            <Field label="Destination — objet">
              <Select value={form.destination_id ?? ""} onChange={(e) => setForm({ ...form, destination_id: e.target.value })} required>
                <option value="">—</option>
                {(form.destination_type === "application" ? applications : equipements).map((o) => (
                  <option key={o.id} value={o.id}>{o.nom}</option>
                ))}
              </Select>
            </Field>
            <Field label="Protocole"><Input value={form.protocole ?? ""} onChange={(e) => setForm({ ...form, protocole: e.target.value })} placeholder="HTTPS, DICOM…" /></Field>
            <Field label="Port"><Input value={form.port ?? ""} onChange={(e) => setForm({ ...form, port: e.target.value })} placeholder="443" /></Field>
          </div>
        )}
        <Field label="SI concernés">
          <div className="flex flex-wrap gap-3 rounded-md border border-border p-2">
            {sis.map((s) => (
              <label key={s.id} className="flex items-center gap-1.5 text-sm">
                <input
                  type="checkbox"
                  checked={siIds.includes(s.id)}
                  onChange={(e) => setSiIds(e.target.checked ? [...siIds, s.id] : siIds.filter((i) => i !== s.id))}
                />
                {s.nom}
              </label>
            ))}
          </div>
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Créer</Button>
        </div>
      </form>
    </Modal>
  );
}
