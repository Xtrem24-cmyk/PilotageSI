import { describe, expect, it } from "vitest";

import { fenetreParDefaut, periodes, NB_MOIS_DEFAUT } from "@/components/Gantt";

describe("fenetreParDefaut", () => {
  it("couvre 15 mois glissants (3 mois passés + 12 à venir)", () => {
    const { debut, fin } = fenetreParDefaut();
    const aujourdhui = new Date();
    expect(debut.getFullYear()).toBe(debut.getMonth() >= 3 ? aujourdhui.getFullYear() : aujourdhui.getFullYear() - 1);
    expect(debut.getDate()).toBe(1);
    const moisEcart = (fin.getFullYear() - debut.getFullYear()) * 12 + fin.getMonth() - debut.getMonth();
    expect(NB_MOIS_DEFAUT).toBe(15);
    // fin = dernier jour du 15e mois (mois de début + 15 - 1 écart calendaire)
    expect(moisEcart).toBe(NB_MOIS_DEFAUT - 1);
    expect(fin.getDate()).toBe(new Date(fin.getFullYear(), fin.getMonth() + 1, 0).getDate());
  });
});

describe("periodes", () => {
  const pxJour = 10;

  it("découpe une fenêtre de 3 mois en 3 périodes mensuelles", () => {
    const debut = new Date(2026, 0, 1);
    const fin = new Date(2026, 3, 0, 23, 59, 59); // 31 mars
    const p = periodes(debut, fin, "mensuelle", pxJour);
    expect(p.map((x) => x.label)).toEqual(["janv. 26", "févr. 26", "mars 26"]);
    // largeur totale ≈ jours de la fenêtre
    const total = p.reduce((s, x) => s + x.largeur, 0);
    expect(total).toBeGreaterThanOrEqual(89 * pxJour - 2);
    expect(total).toBeLessThanOrEqual(90 * pxJour);
  });

  it("regroupe en trimestres, semestres et années", () => {
    const debut = new Date(2026, 0, 1);
    const fin = new Date(2026, 11, 31, 23, 59, 59);
    expect(periodes(debut, fin, "trimestrielle", pxJour).map((x) => x.label))
      .toEqual(["T1 2026", "T2 2026", "T3 2026", "T4 2026"]);
    expect(periodes(debut, fin, "semestrielle", pxJour).map((x) => x.label))
      .toEqual(["S1 2026", "S2 2026"]);
    expect(periodes(debut, fin, "annuelle", pxJour).map((x) => x.label))
      .toEqual(["2026"]);
  });

  it("aligne la première période sur le début réel de la fenêtre (mois incomplet)", () => {
    const debut = new Date(2026, 0, 15);
    const fin = new Date(2026, 2, 31, 23, 59, 59);
    const p = periodes(debut, fin, "mensuelle", pxJour);
    expect(p[0].label).toBe("janv. 26");
    expect(p[0].x).toBe(0);
    // janvier incomplet : ~17 jours
    expect(p[0].largeur).toBeGreaterThan(15 * pxJour - 2);
    expect(p[0].largeur).toBeLessThan(18 * pxJour);
  });
});
