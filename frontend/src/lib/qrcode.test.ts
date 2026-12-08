import { describe, expect, it } from "vitest";
import { encoderQr } from "./qrcode";

describe("encoderQr", () => {
  it("produit une matrice de taille correcte (17 + 4×version)", () => {
    expect(encoderQr("A").length).toBe(21); // version 1
    expect(encoderQr("Bonjour le monde 123").length).toBe(25); // version 2
    expect(encoderQr("y".repeat(200)).length).toBe(57); // version 10
  });

  it("matrice de référence pour « A » (validée contre la bibliothèque qrcode Python, ISO 18004)", () => {
    const attendue = [
      "111111100111001111111",
      "100000101011101000001",
      "101110100010001011101",
      "101110100100001011101",
      "101110101100101011101",
      "100000100010101000001",
      "111111101010101111111",
      "000000000001100000000",
      "101010100011000010010",
      "100111000100001000110",
      "010000101110100010001",
      "101010000110001000100",
      "101001101010101010101",
      "000000001111010101010",
      "111111100001011101111",
      "100000100101110111000",
      "101110101101011101101",
      "101110100000001000110",
      "101110101100100010001",
      "100000100110001000110",
      "111111101000101010111",
    ];
    const m = encoderQr("A", "M");
    expect(m.map((l) => l.map((c) => (c ? "1" : "0")).join(""))).toEqual(attendue);
  });

  it("contient les motifs de repérage, le timing alterné et le module sombre", () => {
    const m = encoderQr("otpauth://totp/test?secret=ABC", "M");
    const n = m.length;
    expect(m[0].slice(0, 7)).toEqual([true, true, true, true, true, true, true]);
    expect(m[2].slice(0, 7)).toEqual([true, false, true, true, true, false, true]); // cœur du motif
    for (let i = 8; i < n - 8; i++) {
      expect(m[6][i]).toBe(i % 2 === 0);
      expect(m[i][6]).toBe(i % 2 === 0);
    }
    expect(m[n - 8][8]).toBe(true);
  });

  it("gère l'UTF-8 (accents) et lève une erreur au-delà de la capacité", () => {
    expect(() => encoderQr("Chaîne avec accents : éàçùî")).not.toThrow();
    expect(() => encoderQr("z".repeat(500))).toThrow();
  });
});
