import { useState } from "react";
import type { ReactNode } from "react";
import { clsx } from "clsx";

export interface ColonneKanban {
  cle: string;
  titre: string;
  classe?: string;
}

/**
 * Vue Kanban générique : colonnes = états/priorités/statuts, cartes = objets.
 * Si `onDepot` est fourni, les cartes sont déplaçables d'une colonne à l'autre
 * (glisser-déposer natif HTML5) et le changement est persisté par le parent.
 */
export default function Kanban<T>({ colonnes, cartes, cleColonne, carte, onDepot, onClicCarte }: {
  colonnes: ColonneKanban[];
  cartes: T[];
  cleColonne: (carte: T) => string;
  carte: (carte: T) => ReactNode;
  onDepot?: (carte: T, colonne: string) => void;
  onClicCarte?: (carte: T) => void;
}) {
  const [survol, setSurvol] = useState<string | null>(null);
  const [dragId, setDragId] = useState<number | null>(null);

  function idDe(carte: T): number | null {
    const v = (carte as unknown as { id?: unknown }).id;
    return typeof v === "number" ? v : null;
  }

  function deposer(colonne: string) {
    if (onDepot && dragId != null) {
      const trouvee = cartes.find((c) => idDe(c) === dragId);
      if (trouvee && cleColonne(trouvee) !== colonne) onDepot(trouvee, colonne);
    }
    setDragId(null);
    setSurvol(null);
  }

  return (
    <div className="flex gap-3 overflow-x-auto pb-2">
      {colonnes.map((col) => {
        const liste = cartes.filter((c) => cleColonne(c) === col.cle);
        return (
          <div
            key={col.cle}
            className={clsx(
              "flex min-w-56 flex-1 flex-col rounded-lg border p-2",
              survol === col.cle ? "border-primary bg-primary/5" : "border-border bg-slate-50",
            )}
            onDragOver={(e) => {
              if (onDepot) {
                e.preventDefault();
                setSurvol(col.cle);
              }
            }}
            onDragLeave={() => setSurvol((s) => (s === col.cle ? null : s))}
            onDrop={(e) => {
              e.preventDefault();
              deposer(col.cle);
            }}
          >
            <div className="mb-2 flex items-center justify-between px-1">
              <span className={clsx("rounded-full px-2 py-0.5 text-2xs font-semibold uppercase tracking-wide", col.classe ?? "bg-slate-200 text-slate-700")}>
                {col.titre}
              </span>
              <span className="text-2xs text-slate-400">{liste.length}</span>
            </div>
            <div className="flex flex-col gap-2">
              {liste.map((c) => (
                <div
                  key={idDe(c) ?? undefined}
                  draggable={!!onDepot}
                  onDragStart={() => setDragId(idDe(c))}
                  onDragEnd={() => { setDragId(null); setSurvol(null); }}
                  onClick={onClicCarte ? () => onClicCarte(c) : undefined}
                  className={clsx(
                    "cursor-grab rounded-md border border-border bg-white p-2 text-sm shadow-sm transition",
                    onClicCarte && "cursor-pointer hover:shadow",
                    dragId === idDe(c) && "opacity-50",
                  )}
                >
                  {carte(c)}
                </div>
              ))}
              {liste.length === 0 && (
                <div className="rounded-md border border-dashed border-slate-200 p-3 text-center text-2xs text-slate-300">
                  {onDepot ? "Déposer ici" : "—"}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
