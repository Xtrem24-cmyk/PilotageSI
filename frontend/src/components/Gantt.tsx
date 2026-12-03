import { useEffect, useMemo, useRef, useState } from "react";
import type { Tache } from "@/lib/types";
import { dateFr } from "@/lib/format";

const LARG_ETIQUETTE = 220;
const JOUR_PX = 24;

function parseDate(s: string): Date {
  return new Date(s + "T12:00:00");
}

function ajouterJours(d: Date, n: number): Date {
  const c = new Date(d);
  c.setDate(c.getDate() + n);
  return c;
}

export default function Gantt({ taches, onSelection }: { taches: Tache[]; onSelection?: (t: Tache) => void }) {
  const plage = useMemo(() => {
    const dates = taches.flatMap((t) => [t.date_debut, t.date_fin]).filter((d): d is string => !!d);
    if (dates.length === 0) return null;
    const min = new Date(Math.min(...dates.map((d) => parseDate(d).getTime())));
    const max = new Date(Math.max(...dates.map((d) => parseDate(d).getTime())));
    const debut = ajouterJours(min, -((min.getDay() + 6) % 7) - 1);
    const fin = ajouterJours(max, 2);
    const jours = Math.max(Math.round((fin.getTime() - debut.getTime()) / 86400000), 14);
    return { debut, fin: ajouterJours(debut, jours), jours };
  }, [taches]);

  const [info, setInfo] = useState<Tache | null>(null);
  const conteneur = useRef<HTMLDivElement>(null);

  if (!plage) {
    return <div className="py-8 text-center text-sm text-slate-400">Renseignez au moins une tâche avec des dates pour afficher le Gantt.</div>;
  }

  const mois: { label: string; x: number; largeur: number }[] = [];
  let curseur = new Date(plage.debut);
  while (curseur < plage.fin) {
    const suivant = new Date(curseur.getFullYear(), curseur.getMonth() + 1, 1);
    const j1 = Math.max(0, Math.round((curseur.getTime() - plage.debut.getTime()) / 86400000));
    const j2 = Math.min(plage.jours, Math.round((suivant.getTime() - plage.debut.getTime()) / 86400000));
    mois.push({ label: curseur.toLocaleDateString("fr-FR", { month: "short", year: "2-digit" }), x: j1 * JOUR_PX, largeur: (j2 - j1) * JOUR_PX });
    curseur = suivant;
  }

  const aujourdhuiX = ((Date.now() - plage.debut.getTime()) / 86400000) * JOUR_PX;

  return (
    <div ref={conteneur} className="overflow-x-auto rounded-md border border-border">
      <div className="min-w-max">
        <div className="flex border-b border-border bg-slate-50 text-2xs">
          <div className="w-[220px] shrink-0 border-r border-border px-2 py-1 font-semibold">Tâche</div>
          <div className="relative" style={{ width: plage.jours * JOUR_PX }}>
            {mois.map((m) => (
              <div key={m.label + m.x} className="absolute top-0 h-6 border-r border-border px-1 pt-1 font-medium" style={{ left: m.x, width: m.largeur }}>
                {m.label}
              </div>
            ))}
          </div>
        </div>
        <div className="relative">
          {taches.map((t) => {
            const debutX = t.date_debut ? Math.round((parseDate(t.date_debut).getTime() - plage.debut.getTime()) / 86400000) * JOUR_PX : 0;
            const finX = t.date_fin ? Math.round((parseDate(t.date_fin).getTime() - plage.debut.getTime()) / 86400000) * JOUR_PX : debutX + JOUR_PX;
            const largeur = Math.max(finX - debutX, JOUR_PX / 2);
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
                <div className="relative" style={{ width: plage.jours * JOUR_PX }}>
                  {t.est_jalon ? (
                    <span
                      className="absolute top-1/2 -ml-[7px] -mt-[7px] text-amber-500"
                      style={{ left: debutX }}
                      title={`${t.libelle} — ${dateFr(t.date_fin)}`}
                    >
                      ◆
                    </span>
                  ) : (
                    <div
                      className="absolute top-1/2 -mt-[9px] flex h-[18px] items-center overflow-hidden rounded bg-cyan-700"
                      style={{ left: debutX, width: largeur }}
                      title={`${t.libelle} : ${dateFr(t.date_debut)} → ${dateFr(t.date_fin)} (${t.avancement} %)`}
                    >
                      <div className="h-full bg-cyan-400" style={{ width: `${t.avancement}%` }} />
                    </div>
                  )}
                </div>
              </div>
            );
          })}
          <div className="absolute top-0 bottom-0 z-10 w-0.5 bg-red-500/70" style={{ left: LARG_ETIQUETTE + aujourdhuiX }} title="Aujourd'hui" />
        </div>
      </div>
      {info && (
        <div className="border-t border-border bg-slate-50 px-3 py-2 text-xs text-slate-600">
          <strong>{info.libelle}</strong> — {dateFr(info.date_debut)} → {dateFr(info.date_fin)} · avancement {info.avancement} % · charge prévue {info.charge_prevue} j
          <button className="ml-3 text-primary underline" onClick={() => setInfo(null)}>Fermer</button>
        </div>
      )}
    </div>
  );
}
