import { useEffect, useMemo, useRef, useState } from "react";
import type { Tache } from "@/lib/types";
import { dateFr } from "@/lib/format";
import { Input, Select, Button } from "@/components/ui";

const LARG_ETIQUETTE = 220;
const NB_MOIS_DEFAUT = 15; // fenêtre par défaut : 15 mois glissants

export type VueGantt = "mensuelle" | "trimestrielle" | "semestrielle" | "annuelle";

const VUES: { valeur: VueGantt; libelle: string; pxJour: number }[] = [
  { valeur: "mensuelle", libelle: "Mensuelle", pxJour: 10 },
  { valeur: "trimestrielle", libelle: "Trimestrielle", pxJour: 4 },
  { valeur: "semestrielle", libelle: "Semestrielle", pxJour: 2 },
  { valeur: "annuelle", libelle: "Annuelle", pxJour: 1 },
];

function parseDate(s: string): Date {
  return new Date(s + "T12:00:00");
}

function enIso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function joursEntre(a: Date, b: Date): number {
  return Math.round((b.getTime() - a.getTime()) / 86400000);
}

/** Fenêtre par défaut : 15 mois glissants (3 mois passés + 12 mois à venir). */
function fenetreParDefaut(): { debut: Date; fin: Date } {
  const aujourdhui = new Date();
  const debut = new Date(aujourdhui.getFullYear(), aujourdhui.getMonth() - 3, 1);
  const fin = new Date(debut.getFullYear(), debut.getMonth() + NB_MOIS_DEFAUT, 0, 23, 59, 59);
  return { debut, fin };
}

/** Bornes du sélecteur de dates : 5 ans avant / 10 ans après le mois courant. */
const LIMITE_BASSE = (() => {
  const d = new Date();
  return new Date(d.getFullYear() - 5, d.getMonth(), 1);
})();
const LIMITE_HAUTE = (() => {
  const d = new Date();
  return new Date(d.getFullYear() + 10, d.getMonth() + 1, 0, 23, 59, 59);
})();

/** Périodes (mois / trimestres / semestres / années) traversant la fenêtre. */
function periodes(debut: Date, fin: Date, vue: VueGantt, pxJour: number): { label: string; x: number; largeur: number }[] {
  const resultat: { label: string; x: number; largeur: number }[] = [];
  const pas = vue === "mensuelle" ? 1 : vue === "trimestrielle" ? 3 : vue === "semestrielle" ? 6 : 12;
  // aligner sur le début de période (année / semestre / trimestre / mois)
  let curseur =
    pas === 12
      ? new Date(debut.getFullYear(), 0, 1)
      : new Date(debut.getFullYear(), Math.floor(debut.getMonth() / pas) * pas, 1);
  while (curseur < fin) {
    const suivant = new Date(curseur.getFullYear(), curseur.getMonth() + pas, 1);
    const d1 = Math.max(0, joursEntre(debut, curseur));
    const d2 = Math.min(joursEntre(debut, fin), joursEntre(debut, suivant));
    if (d2 > d1) {
      const label =
        pas === 1
          ? curseur.toLocaleDateString("fr-FR", { month: "short", year: "2-digit" })
          : pas === 3
            ? `T${Math.floor(curseur.getMonth() / 3) + 1} ${curseur.getFullYear()}`
            : pas === 6
              ? `S${curseur.getMonth() < 6 ? 1 : 2} ${curseur.getFullYear()}`
              : String(curseur.getFullYear());
      resultat.push({ label, x: d1 * pxJour, largeur: Math.max((d2 - d1) * pxJour, 1) });
    }
    curseur = suivant;
  }
  return resultat;
}

/** Gantt réutilisable : fenêtre par défaut de 15 mois glissants, vues mensuelle /
 * trimestrielle / semestrielle / annuelle, filtre entre deux dates. */
export default function Gantt({ taches, onSelection }: { taches: Tache[]; onSelection?: (t: Tache) => void }) {
  const [vue, setVue] = useState<VueGantt>("mensuelle");
  const [duFiltre, setDuFiltre] = useState("");
  const [auFiltre, setAuFiltre] = useState("");
  const [info, setInfo] = useState<Tache | null>(null);
  const conteneur = useRef<HTMLDivElement>(null);

  const fenetre = useMemo(() => {
    let debut = fenetreParDefaut().debut;
    let fin = fenetreParDefaut().fin;
    const parseOk = (v: string) => v && !Number.isNaN(new Date(v + "T12:00:00").getTime());
    if (parseOk(duFiltre)) debut = new Date(duFiltre + "T00:00:00");
    if (parseOk(auFiltre)) fin = new Date(auFiltre + "T23:59:59");
    if (debut > fin) [debut, fin] = [fin, debut];
    return { debut, fin };
  }, [duFiltre, auFiltre]);

  const pxJour = VUES.find((v) => v.valeur === vue)?.pxJour ?? 10;
  const jours = Math.max(joursEntre(fenetre.debut, fenetre.fin), 1);
  const largeur = jours * pxJour;
  const periods = useMemo(
    () => periodes(fenetre.debut, fenetre.fin, vue, pxJour),
    [fenetre.debut, fenetre.fin, vue, pxJour],
  );

  const tachesAffichees = useMemo(
    () => taches.filter((t) => t.date_debut || t.date_fin),
    [taches],
  );

  useEffect(() => {
    if (info && !tachesAffichees.some((t) => t.id === info.id)) setInfo(null);
  }, [tachesAffichees, info]);

  const decalage = (iso: string | null): number | null => {
    if (!iso) return null;
    const d = parseDate(iso);
    if (Number.isNaN(d.getTime())) return null;
    return (d.getTime() - fenetre.debut.getTime()) / 86400000;
  };

  const aujourdhuiX = (Date.now() - fenetre.debut.getTime()) / 86400000 * pxJour;
  const aujourdhuiVisible = aujourdhuiX >= 0 && aujourdhuiX <= largeur;

  const reinitialiser = () => {
    setDuFiltre("");
    setAuFiltre("");
  };

  return (
    <div>
      {/* Barre de contrôle : vue + filtre entre deux dates */}
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Select className="w-40 text-xs" value={vue} onChange={(e) => setVue(e.target.value as VueGantt)} title="Niveau de détail">
          {VUES.map((v) => (
            <option key={v.valeur} value={v.valeur}>Vue {v.libelle}</option>
          ))}
        </Select>
        <div className="flex items-center gap-1 text-xs text-slate-500">
          <span>Du</span>
          <Input
            type="date"
            className="w-32 text-xs"
            value={duFiltre}
            min={enIso(LIMITE_BASSE)}
            max={enIso(LIMITE_HAUTE)}
            onChange={(e) => setDuFiltre(e.target.value)}
          />
          <span>au</span>
          <Input
            type="date"
            className="w-32 text-xs"
            value={auFiltre}
            min={enIso(LIMITE_BASSE)}
            max={enIso(LIMITE_HAUTE)}
            onChange={(e) => setAuFiltre(e.target.value)}
          />
        </div>
        <Button size="sm" variant="ghost" onClick={reinitialiser} title={`Fenêtre par défaut : ${NB_MOIS_DEFAUT} mois glissants`}>
          ↺ {NB_MOIS_DEFAUT} mois glissants
        </Button>
      </div>

      {tachesAffichees.length === 0 ? (
        <div className="py-8 text-center text-sm text-slate-400">Renseignez au moins une tâche avec des dates pour afficher le Gantt.</div>
      ) : (
        <div ref={conteneur} className="overflow-x-auto rounded-md border border-border">
          <div className="min-w-max">
            <div className="flex border-b border-border bg-slate-50 text-2xs">
              <div className="flex w-[220px] shrink-0 items-center border-r border-border px-2 py-1 font-semibold">
                Tâche
              </div>
              <div className="relative" style={{ width: largeur }}>
                {periods.map((p) => (
                  <div
                    key={p.label + p.x}
                    className="absolute top-0 h-6 border-r border-border px-1 pt-1 font-medium"
                    style={{ left: p.x, width: p.largeur }}
                  >
                    {p.largeur > 24 ? p.label : ""}
                  </div>
                ))}
              </div>
            </div>
            <div className="relative">
              {tachesAffichees.map((t) => {
                const g = decalage(t.date_debut);
                const d = decalage(t.date_fin);
                const gClamp = g ?? 0;
                const dClamp = d ?? Math.min(jours, gClamp + 1);
                const horsPeriode = dClamp <= 0 || gClamp >= jours;
                const gauche = Math.max(0, Math.min(gClamp, jours)) * pxJour;
                const droite = Math.max(0, Math.min(dClamp, jours)) * pxJour;
                const largeurBarre = Math.max(droite - gauche, pxJour / 2);
                return (
                  <div key={t.id} className="flex border-b border-slate-100 hover:bg-slate-50" style={{ height: 28 }}>
                    <div
                      className="flex w-[220px] shrink-0 cursor-pointer items-center gap-1 border-r border-border px-2 text-xs"
                      onClick={() => { setInfo(t); onSelection?.(t); }}
                      title={t.libelle}
                    >
                      {t.est_jalon && <span className="text-amber-500">◆</span>}
                      <span className="truncate">{t.libelle}</span>
                    </div>
                    <div className="relative" style={{ width: largeur }}>
                      {horsPeriode ? (
                        <span
                          className="absolute top-1/2 -mt-[7px] text-2xs text-slate-300"
                          style={{ left: gClamp >= jours ? largeur - 14 : 4 }}
                          title={`${t.libelle} : ${dateFr(t.date_debut)} → ${dateFr(t.date_fin)} (hors période affichée)`}
                        >
                          {gClamp >= jours ? "▸" : "◂"}
                        </span>
                      ) : t.est_jalon ? (
                        <span
                          className="absolute top-1/2 -ml-[7px] -mt-[7px] text-amber-500"
                          style={{ left: gauche }}
                          title={`${t.libelle} — ${dateFr(t.date_fin)}`}
                        >
                          ◆
                        </span>
                      ) : (
                        <div
                          className="absolute top-1/2 -mt-[9px] flex h-[18px] items-center overflow-hidden rounded bg-cyan-700"
                          style={{ left: gauche, width: largeurBarre }}
                          title={`${t.libelle} : ${dateFr(t.date_debut)} → ${dateFr(t.date_fin)} (${t.avancement} %)`}
                        >
                          <div className="h-full bg-cyan-400" style={{ width: `${t.avancement}%` }} />
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
              {aujourdhuiVisible && (
                <div
                  className="absolute top-0 bottom-0 z-10 w-0.5 bg-red-500/70"
                  style={{ left: LARG_ETIQUETTE + aujourdhuiX }}
                  title="Aujourd'hui"
                />
              )}
            </div>
          </div>
        </div>
      )}

      {info && (
        <div className="border-t border-border bg-slate-50 px-3 py-2 text-xs text-slate-600">
          <strong>{info.libelle}</strong> — {dateFr(info.date_debut)} → {dateFr(info.date_fin)} · avancement {info.avancement} % · charge prévue {info.charge_prevue} j
          <button className="ml-3 text-primary underline" onClick={() => setInfo(null)}>Fermer</button>
        </div>
      )}
    </div>
  );
}

export { fenetreParDefaut, periodes, NB_MOIS_DEFAUT };
