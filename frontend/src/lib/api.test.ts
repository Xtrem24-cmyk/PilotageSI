import { describe, expect, it } from "vitest";
import { formateDetailValidation } from "./api";

describe("formateDetailValidation", () => {
  it("formate une erreur 422 Pydantic en message lisible", () => {
    const detail = [
      {
        type: "less_than_equal",
        loc: ["body", "impact"],
        msg: "Input should be less than or equal to 4",
        input: 5,
        ctx: { le: 4 },
      },
    ];
    expect(formateDetailValidation(detail)).toBe("Données invalides — Impact : doit être au plus 4");
  });

  it("gère plusieurs erreurs et les champs sans libellé connu", () => {
    const detail = [
      { type: "missing", loc: ["body", "nom"], msg: "Field required", ctx: {} },
      { type: "string_too_long", loc: ["body", "description"], msg: "too long", ctx: { max_length: 200 } },
    ];
    const message = formateDetailValidation(detail);
    expect(message).toContain("nom : est obligatoire");
    expect(message).toContain("description");
  });

  it("retourne le JSON brut pour un détail non tableau", () => {
    expect(formateDetailValidation({ cle: "valeur" })).toBe('{"cle":"valeur"}');
  });
});
