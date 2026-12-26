// Paleta y utilidades del estilo «plano moderno» de Trendverso (sin contornos, 1 tono + 1 sombra).
export const W = 1080;
export const H = 1920;

export const PIEL = {
  clara: "#f1c7a3",
  media: "#d9a066",
  morena: "#b97a4f",
  oscura: "#7a4a2c",
  muy_oscura: "#5a3420",
} as const;

export const PELO = {
  negro: "#22150f",
  castano: "#5b3a22",
  rubio: "#e3b85a",
  pelirrojo: "#b5482a",
  canoso: "#cfcfd6",
  morado: "#7c3aed",
} as const;

export const MARCA = {
  morado: "#8b5cf6",
  naranja: "#f97316",
  amarillo: "#fbbf24",
  crema: "#fff7e6",
  noche: "#1b1446",
  noche2: "#3b1d6e",
  rojo: "#ef4444",
  azul: "#3b82f6",
  verde: "#22c55e",
};

// oscurece/aclara un color hex (k<1 oscurece)
export function tono(hex: string, k: number): string {
  const h = hex.replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
  const r = Math.max(0, Math.min(255, Math.round(((n >> 16) & 255) * k)));
  const g = Math.max(0, Math.min(255, Math.round(((n >> 8) & 255) * k)));
  const b = Math.max(0, Math.min(255, Math.round((n & 255) * k)));
  return "#" + ((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1);
}

// aleatorio determinista
export function rnd(seed: number) {
  let s = seed >>> 0 || 1;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

export const FUENTE_TITULO = "Poppins";
export const FUENTE_TEXTO = "Inter";
