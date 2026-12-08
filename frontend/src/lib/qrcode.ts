/**
 * Générateur QR code interne (aucune dépendance externe — fonctionne 100 % hors ligne).
 * Mode octets, niveaux L/M, versions 1 à 10 (jusqu'à 271 octets en L).
 * Sortie : matrice booléenne convertible en SVG.
 */

const EXP: number[] = new Array(256);
const LOG: number[] = new Array(256);
(function initGalois() {
  let x = 1;
  for (let i = 0; i < 255; i++) {
    EXP[i] = x;
    LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= 0x11d;
  }
  EXP[255] = EXP[0];
  LOG[0] = 0;
})();

function gmul(a: number, b: number): number {
  if (a === 0 || b === 0) return 0;
  return EXP[(LOG[a] + LOG[b]) % 255];
}

/** Structure des blocs Reed-Solomon : [L, M, Q, H] par version. Chaque groupe : [nbBlocs, totalCW, dataCW]. */
const RS_BLOCKS: number[][][] = [
  /* v1 */ [[1, 26, 19], [1, 26, 16], [1, 26, 13], [1, 26, 9]],
  /* v2 */ [[1, 44, 34], [1, 44, 28], [1, 44, 22], [1, 44, 16]],
  /* v3 */ [[1, 70, 55], [1, 70, 44], [2, 35, 17], [2, 35, 13]],
  /* v4 */ [[1, 100, 80], [2, 50, 32], [2, 50, 24], [4, 25, 9]],
  /* v5 */ [[1, 134, 108], [2, 67, 43], [2, 33, 15, 2, 34, 16], [2, 33, 11, 2, 34, 12]],
  /* v6 */ [[2, 86, 68], [4, 43, 27], [4, 43, 19], [4, 43, 15]],
  /* v7 */ [[2, 98, 78], [4, 49, 31], [2, 32, 14, 4, 33, 15], [4, 39, 13, 1, 40, 14]],
  /* v8 */ [[2, 121, 97], [2, 60, 38, 2, 61, 39], [4, 40, 18, 2, 41, 19], [4, 40, 14, 2, 41, 15]],
  /* v9 */ [[2, 146, 116], [3, 58, 36, 2, 59, 37], [4, 36, 16, 4, 37, 17], [4, 36, 12, 4, 37, 13]],
  /* v10 */ [[2, 86, 68, 2, 87, 69], [4, 69, 43, 1, 70, 44], [6, 43, 19, 2, 44, 20], [6, 43, 15, 2, 44, 16]],
];

const ALIGNMENT: number[][] = [
  [], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50],
];

export type NiveauCorrection = "L" | "M" | "Q" | "H";
const NIVEAU_INDEX: Record<NiveauCorrection, number> = { L: 0, M: 1, Q: 2, H: 3 };

function blocs(version: number, niveau: NiveauCorrection): number[] {
  return RS_BLOCKS[version - 1][NIVEAU_INDEX[niveau]];
}

function totalDataCodewords(version: number, niveau: NiveauCorrection): number {
  const b = blocs(version, niveau);
  let total = 0;
  for (let i = 0; i < b.length; i += 3) total += b[i] * b[i + 2];
  return total;
}

/** Reste de la division polynomiale sur GF(256) (Reed-Solomon). */
function resteRsv(donnees: number[], nbEc: number): number[] {
  // Polynôme générateur g(x) = ∏ (x - α^i), i = 0..nbEc-1
  let generateur = [1];
  for (let i = 0; i < nbEc; i++) {
    const suivant = new Array(generateur.length + 1).fill(0);
    for (let j = 0; j < generateur.length; j++) {
      suivant[j] ^= gmul(generateur[j], EXP[i]);
      suivant[j + 1] ^= generateur[j];
    }
    generateur = suivant;
  }
  generateur = generateur.reverse(); // construction bas degré d'abord → division haut degré d'abord
  // dividende = données * x^nbEc
  const dividende = new Array(donnees.length + nbEc).fill(0);
  donnees.forEach((d, i) => (dividende[i] = d));
  for (let i = 0; i < donnees.length; i++) {
    const coef = dividende[i];
    if (coef === 0) continue;
    for (let j = 1; j < generateur.length; j++) dividende[i + j] ^= gmul(generateur[j], coef);
  }
  return dividende.slice(donnees.length);
}

function degreBit(v: number): number {
  return 32 - Math.clz32(v);
}

/** Bits d'information de format (BCH 15 bits, masqué 0x5412). */
function bitsFormat(niveau: NiveauCorrection, masque: number): number {
  const bitsNiveau: Record<NiveauCorrection, number> = { L: 1, M: 0, Q: 3, H: 2 };
  const data = (bitsNiveau[niveau] << 3) | masque;
  const G15 = 0x537;
  let d = data << 10;
  while (degreBit(d) - degreBit(G15) >= 0) d ^= G15 << (degreBit(d) - degreBit(G15));
  return ((data << 10) | d) ^ 0x5412;
}

/** Bits d'information de version (BCH 18 bits, non masqués) — versions >= 7. */
function bitsVersion(version: number): number {
  const G18 = 0x1f25;
  let d = version << 12;
  while (degreBit(d) - degreBit(G18) >= 0) d ^= G18 << (degreBit(d) - degreBit(G18));
  return (version << 12) | d;
}

function masque0(ligne: number, col: number): boolean {
  return (ligne + col) % 2 === 0;
}

export function encoderQr(texte: string, niveau: NiveauCorrection = "M"): boolean[][] {
  const octets = new TextEncoder().encode(texte);

  // Choisit la version minimale compatible
  let version = 0;
  for (let v = 1; v <= 10; v++) {
    const bitsCompte = v <= 9 ? 8 : 16;
    const bitsUtiles = 4 + bitsCompte + octets.length * 8;
    if (bitsUtiles <= totalDataCodewords(v, niveau) * 8) {
      version = v;
      break;
    }
  }
  if (!version) throw new Error("Données trop longues pour un QR code (max ~270 octets)");

  // Codage des données (mode octets 0100)
  const bits: number[] = [];
  const ajouter = (valeur: number, longueur: number) => {
    for (let i = longueur - 1; i >= 0; i--) bits.push((valeur >> i) & 1);
  };
  ajouter(0b0100, 4);
  ajouter(octets.length, version <= 9 ? 8 : 16);
  octets.forEach((o) => ajouter(o, 8));

  const capacite = totalDataCodewords(version, niveau) * 8;
  ajouter(0, Math.min(4, capacite - bits.length)); // terminateur
  while (bits.length % 8 !== 0) bits.push(0);
  const codewordsDonnees: number[] = [];
  for (let i = 0; i < bits.length; i += 8) {
    let octet = 0;
    for (let j = 0; j < 8; j++) octet = (octet << 1) | bits[i + j];
    codewordsDonnees.push(octet);
  }
  for (let pad = 0; codewordsDonnees.length < totalDataCodewords(version, niveau); pad++) {
    codewordsDonnees.push(pad % 2 === 0 ? 0xec : 0x11);
  }

  // Découpage en blocs + codewords de correction, entrelacés
  const structure = blocs(version, niveau);
  const blocsD: number[][] = [];
  const blocsEc: number[][] = [];
  let curseur = 0;
  for (let g = 0; g < structure.length; g += 3) {
    const [nb, totalCw, dataCw] = [structure[g], structure[g + 1], structure[g + 2]];
    const ecParBloc = totalCw - dataCw;
    for (let b = 0; b < nb; b++) {
      const bloc = codewordsDonnees.slice(curseur, curseur + dataCw);
      curseur += dataCw;
      blocsD.push(bloc);
      blocsEc.push(resteRsv(bloc, ecParBloc));
    }
  }
  const maxDc = Math.max(...blocsD.map((b) => b.length));
  const maxEc = Math.max(...blocsEc.map((b) => b.length));
  const sequence: number[] = [];
  for (let i = 0; i < maxDc; i++) blocsD.forEach((b) => i < b.length && sequence.push(b[i]));
  for (let i = 0; i < maxEc; i++) blocsEc.forEach((b) => i < b.length && sequence.push(b[i]));

  // Matrice
  const taille = 17 + 4 * version;
  const m: (boolean | null)[][] = Array.from({ length: taille }, () => new Array(taille).fill(null));
  const poser = (ligne: number, col: number, valeur: boolean) => {
    m[ligne][col] = valeur;
  };

  // Motifs de repérage (3 coins + séparateurs)
  const repere = (ligne: number, col: number) => {
    for (let r = -1; r <= 7; r++) {
      if (ligne + r < 0 || ligne + r >= taille) continue;
      for (let c = -1; c <= 7; c++) {
        if (col + c < 0 || col + c >= taille) continue;
        const bord = (r >= 0 && r <= 6 && (c === 0 || c === 6)) || (c >= 0 && c <= 6 && (r === 0 || r === 6));
        const centre = r >= 2 && r <= 4 && c >= 2 && c <= 4;
        poser(ligne + r, col + c, bord || centre);
      }
    }
  };
  repere(0, 0);
  repere(0, taille - 7);
  repere(taille - 7, 0);

  // Motifs d'alignement
  const positions = ALIGNMENT[version - 1];
  for (const r of positions) {
    for (const c of positions) {
      if (m[r][c] !== null) continue;
      for (let dr = -2; dr <= 2; dr++) {
        for (let dc = -2; dc <= 2; dc++) {
          poser(r + dr, c + dc, dr === -2 || dr === 2 || dc === -2 || dc === 2 || (dr === 0 && dc === 0));
        }
      }
    }
  }

  // Motifs de synchronisation (timing)
  for (let i = 8; i < taille - 8; i++) {
    if (m[6][i] === null) poser(6, i, i % 2 === 0);
    if (m[i][6] === null) poser(i, 6, i % 2 === 0);
  }

  // Information de format (masque 0, niveau choisi) + module sombre
  const bf = bitsFormat(niveau, 0);
  for (let i = 0; i < 15; i++) {
    const bit = ((bf >> i) & 1) === 1;
    if (i < 6) poser(i, 8, bit);
    else if (i < 8) poser(i + 1, 8, bit);
    else poser(taille - 15 + i, 8, bit);
    if (i < 8) poser(8, taille - 1 - i, bit);
    else if (i < 9) poser(8, 15 - i, bit);
    else poser(8, 14 - i, bit);
  }
  poser(taille - 8, 8, true);

  // Information de version (v >= 7)
  if (version >= 7) {
    const bv = bitsVersion(version);
    for (let i = 0; i < 18; i++) {
      const bit = ((bv >> i) & 1) === 1;
      poser(Math.floor(i / 3), i % 3 + taille - 11, bit);
      poser(i % 3 + taille - 11, Math.floor(i / 3), bit);
    }
  }

  // Placement des données en zigzag avec masque 0
  let inc = -1;
  let ligne = taille - 1;
  let bitIndex = 7;
  let byteIndex = 0;
  for (let col = taille - 1; col > 0; col -= 2) {
    if (col === 6) col--;
    while (true) {
      for (let c = 0; c < 2; c++) {
        if (m[ligne][col - c] === null) {
          let sombre = false;
          if (byteIndex < sequence.length) sombre = ((sequence[byteIndex] >>> bitIndex) & 1) === 1;
          if (masque0(ligne, col - c)) sombre = !sombre;
          poser(ligne, col - c, sombre);
          bitIndex--;
          if (bitIndex === -1) {
            byteIndex++;
            bitIndex = 7;
          }
        }
      }
      ligne += inc;
      if (ligne < 0 || ligne >= taille) {
        ligne -= inc;
        inc = -inc;
        break;
      }
    }
  }

  return m.map((l) => l.map((c) => c === true));
}
