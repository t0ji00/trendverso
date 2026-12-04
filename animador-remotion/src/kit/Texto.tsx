// Texto que SIEMPRE cabe: mide con measureText y reduce o parte en líneas hasta entrar en el ancho.
import React from "react";
import { measureText } from "@remotion/layout-utils";
import { FUENTE_TITULO, FUENTE_TEXTO, tono } from "./estilo";

export function ajustar(texto: string, maxAncho: number, maxPx: number, maxLineas = 3, fuente = FUENTE_TITULO, peso = "700", minPx = 26) {
  const palabras = texto.split(/\s+/).filter(Boolean);
  for (let px = maxPx; px >= minPx; px -= 2) {
    const ancho = (s: string) => measureText({ text: s, fontFamily: fuente, fontSize: px, fontWeight: peso, letterSpacing: "0px" }).width;
    const lineas: string[] = [];
    let cur = "";
    let ok = true;
    for (const w of palabras) {
      const prueba = cur ? cur + " " + w : w;
      if (ancho(prueba) <= maxAncho) cur = prueba;
      else {
        if (!cur) { ok = false; break; }
        lineas.push(cur);
        cur = w;
        if (ancho(w) > maxAncho) { ok = false; break; }
      }
    }
    if (cur) lineas.push(cur);
    if (ok && lineas.length <= maxLineas) return { px, lineas };
  }
  // no cupo: partir palabra por palabra al tamaño mínimo (nunca una sola línea desbordada)
  const px = Math.max(14, Math.min(minPx, maxPx));
  const ancho = (q: string) => measureText({ text: q, fontFamily: fuente, fontSize: px, fontWeight: peso, letterSpacing: "0px" }).width;
  const lineas: string[] = [];
  let cur = "";
  for (const w of palabras) {
    const prueba = cur ? cur + " " + w : w;
    if (!cur || ancho(prueba) <= maxAncho) cur = prueba; else { lineas.push(cur); cur = w; }
  }
  if (cur) lineas.push(cur);
  return { px, lineas };
}

export const TextoAjustado: React.FC<{
  texto: string; x: number; y: number; maxAncho: number; maxPx: number; maxLineas?: number; color?: string;
  fuente?: string; peso?: string; ancla?: "middle" | "start"; borde?: string; resaltar?: string[]; colorResalte?: string; minPx?: number;
}> = ({ texto, x, y, maxAncho, maxPx, maxLineas = 3, color = "#fff", fuente = FUENTE_TITULO, peso = "700", ancla = "middle", borde, resaltar = [], colorResalte = "#fbbf24", minPx = 26 }) => {
  const { px, lineas } = ajustar(texto, maxAncho, maxPx, maxLineas, fuente, peso, minPx);
  const lh = px * 1.12;
  const y0 = y - ((lineas.length - 1) * lh) / 2;
  const norm = (s: string) => s.toLowerCase().replace(/[^\wáéíóúñü]/g, "");
  const hl = new Set(resaltar.map(norm));
  return (
    <g>
      {lineas.map((ln, i) => (
        <text key={i} x={x} y={y0 + i * lh} fontFamily={fuente} fontWeight={peso} fontSize={px} fill={color} textAnchor={ancla} dominantBaseline="middle"
          stroke={borde} strokeWidth={borde ? px * 0.16 : 0} paintOrder="stroke" strokeLinejoin="round">
          {ln.split(" ").map((w, k) => (
            <tspan key={k} fill={hl.has(norm(w)) ? colorResalte : color}>{(k ? " " : "") + w}</tspan>
          ))}
        </text>
      ))}
    </g>
  );
};

const popIn = (t: number, at: number, dur = 0.45) => {
  const k = Math.min(1, Math.max(0, (t - at) / dur));
  if (k <= 0) return 0;
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(k - 1, 3) + c1 * Math.pow(k - 1, 2);
};

export const Tarjeta: React.FC<{
  t: number; at: number; hasta?: number; texto: string; sub?: string; x?: number; y: number; ancho?: number;
  color?: string; colorTexto?: string; estilo?: "titulo" | "etiqueta" | "cita" | "sello" | "gigante"; resaltar?: string[]; giro?: number;
}> = ({ t, at, hasta, texto, sub, x = 540, y, ancho = 880, color = "#1b1446", colorTexto, estilo = "titulo", resaltar = [], giro = 0 }) => {
  // contraste automático: texto oscuro sobre fondos claros
  const lum = (() => { const h = (color || "#000").replace("#", ""); if (h.length < 6) return 0; const n = parseInt(h.slice(0, 6), 16);
    return (0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255; })();
  if (!colorTexto || (lum > 0.6 && colorTexto.toLowerCase().startsWith("#fff"))) colorTexto = lum > 0.6 ? "#1b1446" : "#ffffff";
  let s = popIn(t, at);
  if (hasta !== undefined && t > hasta) s = Math.max(0, 1 - (t - hasta) / 0.25);
  if (s <= 0.001) return null;
  const flota = Math.sin((t - at) * 2) * 4;
  if (estilo === "gigante") {
    return (
      <g transform={`translate(${x} ${y + flota}) scale(${s}) rotate(${giro})`}>
        <TextoAjustado texto={texto} x={0} y={0} maxAncho={ancho} maxPx={170} maxLineas={2} color={colorTexto} borde={color} resaltar={resaltar} />
        {sub && <TextoAjustado texto={sub} x={0} y={130} maxAncho={ancho * 0.9} maxPx={56} maxLineas={1} color={colorTexto} borde={color} fuente={FUENTE_TEXTO} peso="600" />}
      </g>
    );
  }
  const maxPx = estilo === "etiqueta" ? 48 : estilo === "sello" ? 64 : 84;
  const { px, lineas } = ajustar(texto, ancho - 80, maxPx, estilo === "etiqueta" ? 1 : 3);
  const subFit = sub ? ajustar(sub, ancho - 80, 40, 2, FUENTE_TEXTO, "600") : null;
  const hTit = lineas.length * px * 1.12;
  const hSub = subFit ? subFit.lineas.length * subFit.px * 1.25 + 18 : 0;
  const h = hTit + hSub + (estilo === "etiqueta" ? 34 : 70);
  const w = estilo === "etiqueta" || estilo === "sello"
    ? Math.min(ancho, Math.max(...lineas.map((l) => measureText({ text: l, fontFamily: FUENTE_TITULO, fontSize: px, fontWeight: "700", letterSpacing: "0px" }).width)) + 80)
    : ancho;
  return (
    <g transform={`translate(${x} ${y + flota}) scale(${s}) rotate(${giro + (estilo === "sello" ? -6 : 0)})`}>
      <rect x={-w / 2 + 10} y={-h / 2 + 14} width={w} height={h} rx={estilo === "etiqueta" ? h / 2 : 34} fill="#000" opacity={0.25} />
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={estilo === "etiqueta" ? h / 2 : 34} fill={color} />
      {estilo === "cita" && <text x={-w / 2 + 34} y={-h / 2 + 70} fontFamily={FUENTE_TITULO} fontWeight="700" fontSize={110} fill={tono(color, 1.6)} opacity={0.6}>“</text>}
      <TextoAjustado texto={texto} x={0} y={-h / 2 + (estilo === "etiqueta" ? 17 : 35) + hTit / 2} maxAncho={w - 80} maxPx={maxPx} maxLineas={estilo === "etiqueta" ? 1 : 3} color={colorTexto} resaltar={resaltar} />
      {sub && subFit && <TextoAjustado texto={sub} x={0} y={-h / 2 + 35 + hTit + 18 + (subFit.lineas.length * subFit.px * 1.25) / 2} maxAncho={w - 80} maxPx={40} maxLineas={2} color={colorTexto} fuente={FUENTE_TEXTO} peso="600" />}
    </g>
  );
};

// Subtítulos por frases cortas con la palabra actual resaltada; caja de máx. 920 px, 1-2 líneas.
export interface Palabra { w: string; t0: number; t1: number }
export function frases(palabras: Palabra[], maxPal = 5): Palabra[][] {
  const out: Palabra[][] = [];
  let cur: Palabra[] = [];
  palabras.forEach((p, i) => {
    cur.push(p);
    const fin = /[.,:;!?]$/.test(p.w) || cur.length >= maxPal || (palabras[i + 1] && palabras[i + 1].t0 - p.t1 > 0.45);
    if (fin) { out.push(cur); cur = []; }
  });
  if (cur.length) out.push(cur);
  return out;
}

export const Subtitulos: React.FC<{ t: number; palabras: Palabra[]; y?: number; clave?: string[] }> = ({ t, palabras, y = 1620, clave = [] }) => {
  const fs = React.useMemo(() => frases(palabras), [palabras]);
  const f = fs.find((g) => t >= g[0].t0 - 0.05 && t <= g[g.length - 1].t1 + 0.25);
  if (!f) return null;
  const texto = f.map((p) => p.w.replace(/[.,;:]$/, "")).join(" ");
  const { px, lineas } = ajustar(texto, 860, 62, 2, FUENTE_TITULO, "700", 34);
  const lh = px * 1.18;
  const h = lineas.length * lh + 36;
  const w = Math.min(920, Math.max(...lineas.map((l) => measureText({ text: l, fontFamily: FUENTE_TITULO, fontSize: px, fontWeight: "700", letterSpacing: "0px" }).width)) + 60);
  const actual = f.find((p) => t >= p.t0 && t <= p.t1 + 0.05);
  const entra = Math.min(1, (t - f[0].t0 + 0.05) / 0.12);
  let idx = 0;
  const norm = (s: string) => s.toLowerCase().replace(/[^\wáéíóúñü]/g, "");
  const claves = new Set(clave.map(norm));
  return (
    <g transform={`translate(540 ${y}) scale(${0.9 + 0.1 * entra})`} opacity={entra}>
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={26} fill="#0b0a12" opacity={0.82} />
      {lineas.map((ln, i) => (
        <text key={i} x={0} y={-h / 2 + 18 + lh * (i + 0.5)} textAnchor="middle" dominantBaseline="middle" fontFamily={FUENTE_TITULO} fontWeight="700" fontSize={px}>
          {ln.split(" ").map((w2, k) => {
            const pal = f[idx++];
            const on = pal && actual === pal;
            const key = claves.has(norm(w2));
            return <tspan key={k} fill={on ? "#fbbf24" : key ? "#a78bfa" : "#ffffff"}>{(k ? " " : "") + w2}</tspan>;
          })}
        </text>
      ))}
    </g>
  );
};
