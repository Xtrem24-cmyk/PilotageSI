import { describe, expect, it } from "vitest";

import {
  couleurCriticite,
  couleurStatutEval,
  dateFr,
  euros,
  libelle,
  octets,
} from "./format";

describe("libelle", () => {
  it("retourne un tiret pour une valeur vide", () => {
    expect(libelle(null)).toBe("—");
    expect(libelle(undefined)).toBe("—");
    expect(libelle("")).toBe("—");
  });

  it("traduit les valeurs connues", () => {
    expect(libelle("en_cours")).toBe("En cours");
    expect(libelle("non_conforme")).toBe("Non conforme");
    expect(libelle("controle_interne")).toBe("Contrôle interne");
    expect(libelle("mis_en_oeuvre")).toBe("Mis en œuvre");
    expect(libelle("critique")).toBe("Critique");
  });

  it("humanise les valeurs inconnues", () => {
    expect(libelle("statut_inconnu")).toBe("Statut inconnu");
  });
});

describe("dateFr", () => {
  it("retourne un tiret pour une valeur vide", () => {
    expect(dateFr(null)).toBe("—");
    expect(dateFr("")).toBe("—");
  });

  it("formate une date ISO en format français", () => {
    expect(dateFr("2025-03-07")).toBe("07/03/2025");
  });

  it("formate un horodatage complet", () => {
    expect(dateFr("2025-03-07T14:30:00")).toBe("07/03/2025");
  });

  it("renvoie la valeur brute si non parsable", () => {
    expect(dateFr("pas-une-date")).toBe("pas-une-date");
  });
});

describe("octets", () => {
  it("retourne un tiret pour une valeur vide", () => {
    expect(octets(null)).toBe("—");
  });

  it("formate les octets", () => {
    expect(octets(512)).toBe("512 o");
  });

  it("formate les kilo-octets", () => {
    expect(octets(2048)).toBe("2.0 ko");
  });

  it("formate les méga-octets", () => {
    expect(octets(5 * 1024 * 1024)).toBe("5.0 Mo");
  });
});

describe("euros", () => {
  it("retourne un tiret pour une valeur vide", () => {
    expect(euros(null)).toBe("—");
  });

  it("formate un montant en euros sans décimales", () => {
    const rendu = euros(15000);
    expect(rendu).toContain("15");
    expect(rendu).toContain("€");
  });
});

describe("couleurCriticite", () => {
  it("utilise le rouge au-delà de 16", () => {
    expect(couleurCriticite(20)).toContain("bg-red-600");
  });

  it("utilise l'orange de 12 à 15", () => {
    expect(couleurCriticite(12)).toContain("bg-orange-500");
  });

  it("utilise le jaune de 6 à 11", () => {
    expect(couleurCriticite(6)).toContain("bg-yellow-400");
  });

  it("utilise le vert en dessous de 6", () => {
    expect(couleurCriticite(4)).toContain("bg-green-500");
  });
});

describe("couleurStatutEval", () => {
  it("vert pour conforme / mis en œuvre", () => {
    expect(couleurStatutEval("conforme")).toContain("bg-green-100");
    expect(couleurStatutEval("mis_en_oeuvre")).toContain("bg-green-100");
  });

  it("rouge pour non conforme / non mis en œuvre", () => {
    expect(couleurStatutEval("non_conforme")).toContain("bg-red-100");
    expect(couleurStatutEval("non_mis_en_oeuvre")).toContain("bg-red-100");
  });

  it("gris par défaut pour un statut inconnu", () => {
    expect(couleurStatutEval("inconnu")).toContain("bg-slate-100");
  });
});
