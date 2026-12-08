import { useMemo } from "react";
import { encoderQr } from "@/lib/qrcode";

/** QR code rendu en SVG (encodeur interne, aucune dépendance externe). */
export default function QrCode({ value, size = 148, niveau = "M" }: {
  value: string;
  size?: number;
  niveau?: "L" | "M" | "Q" | "H";
}) {
  const matrice = useMemo(() => encoderQr(value, niveau), [value, niveau]);
  const n = matrice.length;
  return (
    <svg width={size} height={size} viewBox={`0 0 ${n} ${n}`} role="img" aria-label="QR code">
      <rect width={n} height={n} fill="#ffffff" />
      {matrice.map((ligne, r) =>
        ligne.map((sombre, c) =>
          sombre ? <rect key={`${r}-${c}`} x={c} y={r} width={1} height={1} fill="#000000" /> : null,
        ),
      )}
    </svg>
  );
}
