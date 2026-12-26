// Cuatro formatos nuevos de Trendverso, todo dibujado en código:
//  1 ComoFunciona (explicador estilo "cómo funciona"), 2 Mapa (mapa animado), 3 Fisica (pelotas + melodía),
//  4 Chat (chat de grupo del elenco). Comparten: fuente Fredoka, subtítulos amarillos de 1-3 palabras,
//  cámara siempre en movimiento, látigo entre escenas y temblor en los golpes.
import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame, continueRender, delayRender } from "remotion";
import { Personaje } from "./kit/Personaje";

const W = 1080, H = 1920;
const NEGRO = "#0e0f1a", NARANJA = "#f97316", CIAN = "#22d3ee", MAGENTA = "#d946ef", AMARILLO = "#ffd23f", BLANCO = "#f8fafc", GRIS = "#94a3b8", VERDE = "#22c55e", ROJO = "#ef4444";
const rnd = (n: number) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const ease = (k: number) => (k <= 0 ? 0 : k >= 1 ? 1 : k * k * (3 - 2 * k));
const back = (k: number) => { k = Math.min(1, Math.max(0, k)); const c = 1.7; return 1 + (c + 1) * Math.pow(k - 1, 3) + c * Math.pow(k - 1, 2); };
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const ramp = (t: number, a: number, b: number) => ease((t - a) / (b - a));

type Pal = { w: string; t0: number; t1: number };
type Linea = { id: number; quien: string; texto: string; t0: number; t1: number; a: number; b: number; palabras: Pal[] };
type PlanV = { duracion: number; audio: string; lineas: Linea[]; subs: { t0: number; t1: number; txt: string }[]; golpes: number[] };
const norm = (s: string) => s.toLowerCase().replace(/[^a-záéíóúñü0-9]/g, "");
const cuando = (l: Linea, w: string, def = 0) => { const p = l.palabras.find((q) => norm(q.w).startsWith(w)); return p ? p.t0 - l.a : def; };

// ── elenco (looks fijos del kit) ──
export const LOOKS: Record<string, any> = {
  autor: { piel: "morena", pelo: "rizos", colorPelo: "negro", colorRopa: "#17151c", pin: true, semilla: 7, cara: "angular", fisico: "atletico", tatuajeCara: "cruz",
    tatuajesBrazos: true, ropa: "camiseta", tenis: "altos", colorTenis: ["#f5f5f5", "#d62828", "#ffffff"], barba: "no", altura: 1.06, colorPantalon: "#2b3a55", cabeza: 0.86, estampado: true, cadena: true },
  vale: { piel: "clara", pelo: "largo", colorPelo: "castano", ropa: "traje", colorRopa: "#b5179e", colorInterior: "#1f2937", colorPantalon: "#1b1446", altura: 0.98, complexion: 0.9, cara: "angular", cabeza: 0.9 },
  profe: { piel: "clara", pelo: "peinado_atras", colorPelo: "canoso", barba: "candado", lentes: "normales", ropa: "chaqueta", colorRopa: "#7a5230", colorInterior: "#e9e1cf", colorPantalon: "#3a3a44", altura: 1.0, complexion: 1.08, cara: "angular", cabeza: 0.9 },
  turbo: { piel: "media", pelo: "corto", colorPelo: "castano", gorra: "#2563eb", ropa: "sudadera", colorRopa: "#f97316", colorPantalon: "#264653", tenis: "bajos", colorTenis: ["#fbbf24", "#111827", "#ffffff"], altura: 0.95 },
};
const TV = { contorno: 6, ojosGrandes: true };
export const COLOR: Record<string, string> = { autor: NARANJA, vale: "#e879f9", profe: "#fbbf24", turbo: "#60a5fa" };
export const NOMBRE: Record<string, string> = { autor: "el autor", vale: "Vale", profe: "Profe", turbo: "Turbo" };

// Cara del personaje dentro de un círculo (para chat y pelotas).
export const Avatar: React.FC<{ quien: string; x: number; y: number; r: number; t: number; animo?: any; habla?: any; fondo?: string }> = ({ quien, x, y, r, t, animo = "feliz", habla, fondo }) => {
  const id = `av-${quien}-${Math.round(x)}-${Math.round(y)}`; const k = r / 95;
  return <g>
    <defs><clipPath id={id}><circle cx={x} cy={y} r={r} /></clipPath></defs>
    <circle cx={x} cy={y} r={r} fill={fondo ?? COLOR[quien]} />
    <g clipPath={`url(#${id})`}><Personaje {...LOOKS[quien]} {...TV} t={t} x={x} y={y + 470 * k} escala={0.72 * k} animo={animo} habla={habla} sombra={false} /></g>
    <circle cx={x} cy={y} r={r} fill="none" stroke={BLANCO} strokeWidth={Math.max(3, r * 0.07)} />
  </g>;
};

// ── piezas compartidas ──
const useFuentes = () => {
  const [h] = React.useState(() => delayRender("fuentes"));
  React.useEffect(() => {
    const fs = [new FontFace("Fredoka", `url(${staticFile("fonts/Fredoka-700.woff2")})`, { weight: "700" }), new FontFace("Fredoka", `url(${staticFile("fonts/Fredoka-600.woff2")})`, { weight: "600" })];
    Promise.all(fs.map((x) => x.load())).then((ls) => { ls.forEach((x) => (document as any).fonts.add(x)); continueRender(h); }).catch(() => continueRender(h));
  }, [h]);
};
const T: React.FC<{ x: number; y: number; s: number; c?: string; borde?: string; peso?: number; k?: number; rot?: number; ancla?: "middle" | "start" | "end"; children: React.ReactNode }> =
  ({ x, y, s, c = BLANCO, borde = NEGRO, peso = 700, k = 1, rot = 0, ancla = "middle", children }) => k <= 0 ? null :
  <g transform={`translate(${x} ${y}) rotate(${rot}) scale(${back(k)})`}><text x={0} y={s * 0.35} textAnchor={ancla} fontFamily="Fredoka" fontWeight={peso} fontSize={s} fill={c} stroke={borde} strokeWidth={s * 0.16} strokeLinejoin="round" paintOrder="stroke">{children}</text></g>;
const Subs: React.FC<{ t: number; subs: PlanV["subs"]; y?: number }> = ({ t, subs, y = 1560 }) => {
  const s = subs.find((q) => t >= q.t0 && t < q.t1); if (!s) return null;
  const txt = s.txt.toUpperCase(); const fs = Math.min(108, 1500 / Math.max(1, txt.length));
  return <T x={540} y={y} s={fs} c={AMARILLO} k={Math.min(1, (t - s.t0) / 0.12)} rot={(rnd(s.t0 * 10) - 0.5) * 5}>{txt}</T>;
};
const Onda: React.FC<{ x0: number; x1: number; y: number; amp: number; lam: number; fase: number; c: string; w?: number; ruido?: number; seed?: number }> = ({ x0, x1, y, amp, lam, fase, c, w = 10, ruido = 0, seed = 1 }) => {
  let d = ""; for (let x = x0; x <= x1; x += 6) { const n = ruido ? (Math.sin(x * 0.031 + seed) * Math.sin(x * 0.007 + fase * 0.7) + Math.sin(x * 0.09 + seed * 3)) * ruido : 0;
    d += `${x === x0 ? "M" : "L"}${x} ${(y + amp * Math.sin((x / lam) * 2 * Math.PI + fase) + n * amp).toFixed(1)} `; }
  return <path d={d} fill="none" stroke={c} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" />;
};
// cámara + látigo + temblor alrededor de una escena
const Camara: React.FC<{ t: number; i: number; n: number; l: Linea; golpes: number[]; z0?: number; z1?: number; dx?: number; dy?: number; children: React.ReactNode }> = ({ t, i, n, l, golpes, z0 = 1, z1 = 1.08, dx = 0, dy = 0, children }) => {
  const k = (t - l.a) / (l.b - l.a); let z = lerp(z0, z1, k), cx = dx * k, cy = dy * k;
  for (const g of golpes) { const q = t - g; if (q >= 0 && q < 0.3) { const a = (1 - q / 0.3) * 18; cx += Math.sin(q * 95) * a; cy += Math.cos(q * 80) * a; z += (1 - q / 0.3) * 0.04; } }
  const ent = i > 0 && t - l.a < 4 / 30 ? 1 - (t - l.a) / (4 / 30) : 0, sal = i < n - 1 && l.b - t < 3 / 30 ? 1 - (l.b - t) / (3 / 30) : 0;
  const lat = Math.max(ent, sal), lado = ent > 0 ? 1 : -1;
  return <g transform={`translate(${lado * lat * 300} 0)`} style={{ filter: lat > 0 ? `blur(${lat * 14}px)` : undefined }}>
    <g transform={`translate(540 960) scale(${z}) translate(${-540 + cx} ${-960 + cy})`}>{children}</g></g>;
};
const Fondo: React.FC<{ t: number; c1?: string; c2?: string }> = ({ t, c1 = "#151832", c2 = "#0b0c18" }) => (
  <g><defs><radialGradient id="fg" cx="50%" cy="40%" r="75%"><stop offset="0%" stopColor={c1} /><stop offset="100%" stopColor={c2} /></radialGradient></defs>
    <rect width={W} height={H} fill="url(#fg)" />
    {[...Array(26)].map((_, i) => <circle key={i} cx={(rnd(i) * 1300 + t * 12 * (0.5 + rnd(i + 3))) % 1300 - 100} cy={rnd(i + 9) * 1920} r={2 + rnd(i + 4) * 4} fill={BLANCO} opacity={0.08 + rnd(i + 1) * 0.1} />)}</g>
);
const el autor: React.FC<{ t: number; x: number; y: number; escala: number; animo?: any; l?: Linea; entra?: number; mira?: 1 | -1; reaccion?: any }> = ({ t, x, y, escala, animo = "feliz", l, entra = 0, mira = 1, reaccion }) => {
  const k = back(ramp(t, entra, entra + 0.35)); if (k <= 0) return null;
  const habla = l ? l.palabras.map((p) => [p.t0, p.t1, p.w] as [number, number, string]) : undefined;
  return <g transform={`translate(0 ${(1 - k) * 600})`}><Personaje {...LOOKS.autor} {...TV} t={t} x={x} y={y} escala={escala} animo={animo} habla={habla} mira={mira} reacciones={reaccion} /></g>;
};

// ═════════════ 1. CÓMO FUNCIONA: audífonos con cancelación de ruido ═════════════
const Audifonos: React.FC<{ x: number; y: number; s: number; rot?: number; brillo?: number }> = ({ x, y, s, rot = 0, brillo = 0 }) => (
  <g transform={`translate(${x} ${y}) rotate(${rot}) scale(${s})`}>
    <path d="M-170 40 C-170 -210 170 -210 170 40" fill="none" stroke="#1f2937" strokeWidth={46} strokeLinecap="round" />
    <path d="M-170 40 C-170 -210 170 -210 170 40" fill="none" stroke="#374151" strokeWidth={28} strokeLinecap="round" />
    {[-1, 1].map((sd) => <g key={sd} transform={`translate(${sd * 175} 90)`}>
      <rect x={-62} y={-105} width={124} height={210} rx={58} fill="#111827" stroke={BLANCO} strokeWidth={6} />
      <rect x={-44} y={-84} width={88} height={168} rx={42} fill={NARANJA} opacity={0.9} />
      <circle cx={0} cy={0} r={22} fill={NEGRO} /><circle cx={0} cy={0} r={34 + brillo * 30} fill="none" stroke={CIAN} strokeWidth={6} opacity={brillo} />
    </g>)}
  </g>
);
const Icono: React.FC<{ tipo: string; x: number; y: number; k: number }> = ({ tipo, x, y, k }) => k <= 0 ? null : (
  <g transform={`translate(${x} ${y}) scale(${back(k)})`}>
    <circle r={92} fill="#1e2340" stroke={BLANCO} strokeWidth={6} />
    {tipo === "avion" && <g fill={BLANCO}><path d="M-60 6 L50 -4 Q70 0 50 8 L-60 14Z" /><path d="M-5 0 L-40 -50 L-22 -50 L22 0Z" /><path d="M-5 10 L-40 60 L-22 60 L22 10Z" /><path d="M-55 6 L-70 -22 L-58 -22 L-40 6Z" /></g>}
    {tipo === "guagua" && <g><rect x={-62} y={-38} width={124} height={62} rx={12} fill={AMARILLO} stroke={NEGRO} strokeWidth={4} />{[-40, -10, 20].map((wx) => <rect key={wx} x={wx} y={-28} width={22} height={20} rx={4} fill="#7dd3fc" />)}
      <circle cx={-34} cy={28} r={14} fill={NEGRO} /><circle cx={34} cy={28} r={14} fill={NEGRO} /></g>}
    {tipo === "vecino" && <g><rect x={-40} y={-55} width={80} height={110} rx={10} fill="#334155" stroke={BLANCO} strokeWidth={4} /><circle cx={0} cy={-22} r={16} fill={NEGRO} stroke={GRIS} strokeWidth={4} /><circle cx={0} cy={22} r={24} fill={NEGRO} stroke={GRIS} strokeWidth={4} />
      <path d="M50 -30 q14 30 0 60 M64 -44 q22 44 0 88" fill="none" stroke={AMARILLO} strokeWidth={6} strokeLinecap="round" /></g>}
  </g>
);
const CF: Record<number, React.FC<{ t: number; l: Linea; T0: number }>> = {
  1: ({ t, l, T0 }) => { const tMas = cuando(l, "más", 2.6); return <g>
    {[0, 1, 2].map((j) => <Onda key={j} x0={-50} x1={260} y={820 + j * 90} amp={26} lam={120} fase={-T0 * 8 + j} c={ROJO} w={8} ruido={0.5} seed={j} />)}
    {[0, 1, 2].map((j) => <Onda key={j} x0={820} x1={1130} y={820 + j * 90} amp={26} lam={120} fase={T0 * 8 + j} c={ROJO} w={8} ruido={0.5} seed={j + 5} />)}
    <Audifonos x={540} y={900} s={1.35} rot={Math.sin(T0 * 2) * 4} brillo={t > tMas ? 1 : 0} />
    <T x={540} y={430} s={120} c={ROJO} k={ramp(t, 0.6, 0.9)} rot={-4}>RUIDO</T>
    <T x={540} y={570} s={110} c={CIAN} k={ramp(t, tMas, tMas + 0.3)} rot={4}>+ MÁS RUIDO</T>
    <el autor t={T0} x={900} y={2090} escala={1.05} animo={t > tMas ? "sorpresa" : "picaro"} l={l} entra={l.t0 - 0.2} /></g>; },
  2: ({ t, l, T0 }) => { const tA = cuando(l, "avión", 2.3), tG = cuando(l, "guagua", 3.4), tV = cuando(l, "vecino", 4.4);
    return <g>
      <g transform="translate(250 900)"><rect x={-150} y={-260} width={300} height={520} rx={140} fill="#111827" stroke={BLANCO} strokeWidth={8} /><rect x={-110} y={-220} width={220} height={440} rx={110} fill={NARANJA} />
        <g transform="translate(150 -120)"><rect x={-10} y={-34} width={52} height={68} rx={26} fill={GRIS} stroke={BLANCO} strokeWidth={5} />{[0, 1, 2].map((q) => <path key={q} d={`M${58 + q * 26} -30 q14 30 0 60`} fill="none" stroke={CIAN} strokeWidth={6} opacity={0.4 + 0.6 * ((Math.sin(T0 * 8 - q) + 1) / 2)} />)}</g>
        <T x={0} y={330} s={58} c={CIAN} k={ramp(t, 0.5, 0.8)}>MICRÓFONO</T></g>
      {[["avion", 620, tA], ["guagua", 1010, tG], ["vecino", 1400, tV]].map(([tp, y, tt]) => <g key={tp as string}>
        <Icono tipo={tp as string} x={830} y={y as number} k={ramp(t, (tt as number) - 0.2, tt as number)} />
        {t > (tt as number) && [0, 1, 2].map((q) => { const f = ((T0 * 0.9 + q / 3) % 1); return <path key={q} d={`M${720 - f * 260} ${(y as number) - 40} q-30 40 0 80`} fill="none" stroke={ROJO} strokeWidth={7} opacity={1 - f} />; })}</g>)}
    </g>; },
  3: ({ t, T0 }) => <g>
    <Onda x0={-40} x1={330} y={960} amp={60} lam={140} fase={-T0 * 10} c={ROJO} w={10} ruido={0.4} />
    <g transform={`translate(540 960) rotate(${Math.sin(T0 * 3) * 3})`}>
      {[...Array(8)].map((_, i) => <g key={i}><rect x={-170 + i * 44} y={-215} width={14} height={50} fill={GRIS} /><rect x={-170 + i * 44} y={165} width={14} height={50} fill={GRIS} />
        <rect x={-215} y={-170 + i * 44} width={50} height={14} fill={GRIS} /><rect x={165} y={-170 + i * 44} width={50} height={14} fill={GRIS} /></g>)}
      <rect x={-175} y={-175} width={350} height={350} rx={34} fill="#1f2937" stroke={CIAN} strokeWidth={8} />
      <text y={20} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={110} fill={CIAN}>CHIP</text>
      {[...Array(6)].map((_, i) => <rect key={i} x={-130 + i * 46} y={70} width={30} height={10 + ((Math.sin(T0 * 30 + i * 2) + 1) / 2) * 60} fill={NARANJA} transform="scale(1 -1) translate(0 -210)" />)}
    </g>
    <Onda x0={750} x1={1120} y={960} amp={60} lam={140} fase={-T0 * 10} c={CIAN} w={10} ruido={0.4} />
    <T x={540} y={480} s={92} c={AMARILLO} k={ramp(t, 1.2, 1.5)} rot={-3}>MILES DE VECES</T>
    <T x={540} y={600} s={80} k={ramp(t, 1.6, 1.9)} rot={3}>POR SEGUNDO</T></g>,
  4: ({ t, l, T0 }) => { const tBaja = cuando(l, "baja", 3.0); const scan = 200 + ((T0 * 220) % 700);
    return <g>
      <T x={240} y={560} s={70} c={ROJO} ancla="start" k={ramp(t, 0.2, 0.5)}>RUIDO</T>
      <Onda x0={80} x1={1000} y={760} amp={120} lam={330} fase={-T0 * 4} c={ROJO} w={14} />
      <T x={240} y={1060} s={70} c={CIAN} ancla="start" k={ramp(t, 1.0, 1.3)}>ANTI-RUIDO</T>
      {t > 1.0 && <Onda x0={80} x1={1000} y={1260} amp={-120 * ramp(t, 1.0, 1.6)} lam={330} fase={-T0 * 4} c={CIAN} w={14} />}
      <line x1={scan} x2={scan} y1={600} y2={1420} stroke={AMARILLO} strokeWidth={4} strokeDasharray="14 12" opacity={ramp(t, 2, 2.3)} />
      {t > 2.2 && (() => { const ph = (scan / 330) * 2 * Math.PI - T0 * 4; const up = Math.sin(ph) < 0;
        return <g><T x={scan + 70} y={700} s={90} c={ROJO} k={1}>{up ? "▲" : "▼"}</T><T x={scan + 70} y={1200} s={90} c={CIAN} k={1}>{up ? "▼" : "▲"}</T></g>; })()}
      <T x={540} y={420} s={86} c={AMARILLO} k={ramp(t, tBaja, tBaja + 0.3)} rot={-3}>SUBE ↔ BAJA</T></g>; },
  5: ({ t, l, T0 }) => { const tS = cuando(l, "silencio", 2.6); const j = ramp(t, 0.2, tS);
    return <g>
      <Onda x0={80} x1={1000} y={lerp(760, 960, j)} amp={120 * (1 - j * 0.2)} lam={330} fase={-T0 * 4} c={ROJO} w={14} />
      <Onda x0={80} x1={1000} y={lerp(1160, 960, j)} amp={-120 * (1 - j * 0.2)} lam={330} fase={-T0 * 4} c={CIAN} w={14} />
      {t > tS && <rect x={0} y={0} width={W} height={H} fill={NEGRO} opacity={0.75} />}
      {t > tS && <line x1={80} x2={1000} y1={960} y2={960} stroke={BLANCO} strokeWidth={10} strokeLinecap="round" />}
      <T x={540} y={700} s={150} c={BLANCO} k={ramp(t, tS, tS + 0.35)}>SILENCIO</T>
      <T x={540} y={1180} s={120} k={ramp(t, tS + 0.3, tS + 0.6)}>🤫</T></g>; },
  6: ({ t, l, T0 }) => { const tM = cuando(l, "motor", 2.4), tV = cuando(l, "voz", 3.8);
    return <g>
      <line x1={540} x2={540} y1={380} y2={1440} stroke={GRIS} strokeWidth={4} strokeDasharray="12 14" />
      <T x={290} y={480} s={80} k={ramp(t, tM - 0.3, tM)}>MOTOR</T>
      {t > tM - 0.3 && <Onda x0={60} x1={510} y={860} amp={70} lam={110} fase={-T0 * 9} c={NARANJA} w={10} />}
      <T x={290} y={1190} s={170} c={VERDE} k={ramp(t, tM + 0.4, tM + 0.7)}>✓</T>
      <T x={790} y={480} s={80} k={ramp(t, tV - 0.3, tV)}>VOZ</T>
      {t > tV - 0.3 && <Onda x0={570} x1={1020} y={860} amp={70} lam={90} fase={-T0 * 9} c={MAGENTA} w={10} ruido={1.4} seed={T0 * 2} />}
      <T x={790} y={1190} s={110} c={AMARILLO} k={ramp(t, tV + 0.3, tV + 0.6)}>A MEDIAS</T></g>; },
  7: ({ t, l, T0 }) => { const tS = cuando(l, "suegra", 1.4); const rompe = ramp(t, tS, tS + 0.25);
    return <g>
      <g transform={`translate(540 760)`}>
        <path d="M-300 0 Q0 -200 300 0" fill="none" stroke={CIAN} strokeWidth={16} strokeDasharray={rompe > 0 ? "60 30" : "none"} opacity={1 - rompe * 0.5} />
        {rompe > 0 && [...Array(10)].map((_, i) => <rect key={i} x={-40 + Math.cos(i) * 200 * rompe} y={-110 + Math.sin(i * 1.7) * 160 * rompe} width={24} height={24} fill={CIAN} transform={`rotate(${i * 40 + t * 200})`} />)}
        <g transform={`translate(${lerp(-700, 0, ramp(t, 0.1, tS))} ${-260})`}><path d="M-170 -70 h340 a30 30 0 0 1 30 30 v90 a30 30 0 0 1 -30 30 h-240 l-50 50 v-50 h-50 a30 30 0 0 1 -30 -30 v-90 a30 30 0 0 1 30 -30Z" fill={BLANCO} stroke={NEGRO} strokeWidth={6} />
          <text y={22} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={56} fill={NEGRO}>BLA BLA BLA</text></g>
      </g>
      <T x={540} y={330} s={70} c={AMARILLO} k={ramp(t, tS + 0.2, tS + 0.5)} rot={-3}>SUEGRA 1 · AUDÍFONOS 0</T>
      <el autor t={T0} x={540} y={2120} escala={1.25} animo={t > tS ? "picaro" : "sorpresa"} l={l} entra={l.t0 - 0.25} mira={1} reaccion={[{ t: T0 - t + tS + 0.1, tipo: "risa" }]} /></g>; },
  8: ({ t, l, T0 }) => { const flip = Math.cos(T0 * 3); return <g>
    <Audifonos x={540} y={900} s={1.35} rot={Math.sin(T0 * 2) * 4} brillo={1} />
    <g transform={`translate(540 1300) scale(1 ${flip})`}><Onda x0={-420} x1={420} y={0} amp={60} lam={180} fase={-T0 * 6} c={CIAN} w={12} /></g>
    <T x={540} y={450} s={96} c={AMARILLO} k={ramp(t, cuando(l, "ruido", 2) - 0.2, cuando(l, "ruido", 2))} rot={-3}>RUIDO AL REVÉS</T></g>; },
};
export const ComoFunciona: React.FC<{ plan: PlanV }> = ({ plan }) => {
  useFuentes(); const f = useCurrentFrame(); const t = f / 30;
  const i = Math.max(0, plan.lineas.findIndex((e) => t >= e.a && t < e.b)); const l = plan.lineas[i]; const Esc = CF[l.id];
  const cams: [number, number, number, number][] = [[1.15, 1, 0, 0], [1, 1.08, 30, 0], [1.1, 1.18, 0, 20], [1, 1.06, -20, 0], [1.05, 1.2, 0, 0], [1, 1.06, 0, -20], [1.1, 1, 0, 0], [1, 1.15, 0, 0]];
  const [z0, z1, dx, dy] = cams[i];
  return <AbsoluteFill style={{ background: NEGRO }}>
    <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
      <Fondo t={t} />
      <Camara t={t} i={i} n={plan.lineas.length} l={l} golpes={plan.golpes} z0={z0} z1={z1} dx={dx} dy={dy}><Esc t={t - l.a} l={l} T0={t} /></Camara>
      <Subs t={t} subs={plan.subs} />
    </svg><Audio src={staticFile(plan.audio)} /></AbsoluteFill>;
};

// ═════════════ 2. MAPA: La Española ═════════════
type Mapa = { paises: { n: string; d: string }[]; puntos: Record<string, [number, number]> };
const ISLA = ["Dominican Rep.", "Haiti"];
export const MapaVideo: React.FC<{ plan: PlanV; mapa: Mapa }> = ({ plan, mapa }) => {
  useFuentes(); const f = useCurrentFrame(); const t = f / 30;
  const i = Math.max(0, plan.lineas.findIndex((e) => t >= e.a && t < e.b)); const l = plan.lineas[i]; const lt = t - l.a, k = lt / (l.b - l.a);
  const P = mapa.puntos;
  // cámara sobre el mapa: [centro x, centro y, zoom] al inicio y al final de cada escena
  const C: [number, number, number, number, number, number][] = [
    [-400, -100, 0.32, P.isla[0], P.isla[1], 1.25], [-450, -120, 0.55, -420, -100, 0.6], [P.isla[0], P.isla[1], 1.3, P.isla[0], P.isla[1], 1.45],
    [P.isla[0], P.isla[1], 1.45, P.isla[0], P.isla[1], 1.35], [P.isla[0], P.isla[1], 1.4, P.duarte[0], P.duarte[1], 3.2],
    [-300, -60, 0.62, -260, -40, 0.7], [-330, -110, 1.7, -320, -105, 2.1], [P.isla[0], P.isla[1], 0.6, 1900, -1200, 0.1]];
  const [x0, y0, z0, x1, y1, z1] = C[i]; const kk = i === 7 ? ease(Math.min(1, k * 1.6)) : ease(k);
  const zl = Math.exp(lerp(Math.log(z0), Math.log(z1), kk)); let cx = lerp(x0, x1, kk), cy = lerp(y0, y1, kk);
  for (const g of plan.golpes) { const q = t - g; if (q >= 0 && q < 0.3) { cx += Math.sin(q * 95) * (1 - q / 0.3) * 16 / zl; } }
  const isla = ramp(lt, 0, 0.5), rdK = i === 3 ? ramp(lt, cuando(l, "dominicana", 0.6), cuando(l, "dominicana", 0.6) + 0.8) : i > 3 ? 1 : 0, htK = i === 3 ? ramp(lt, cuando(l, "haití", 3), cuando(l, "haití", 3) + 0.6) : i > 3 ? 1 : 0;
  const relleno = (n: string) => {
    if (n === "Dominican Rep.") return rdK > 0 ? `rgba(37,99,235,${0.35 + 0.65 * rdK})` : i >= 0 ? "#f59e0b" : "#334155";
    if (n === "Haiti") return htK > 0 ? `rgba(220,38,38,${0.35 + 0.65 * htK})` : "#f59e0b";
    if (n === "Cuba" && i === 1) return "#64748b";
    return "#263049";
  };
  const sw = 2.5 / zl; const tag = (x: number, y: number, s: number, c: string, txt: string, kk2: number, rot = 0) => kk2 <= 0 ? null :
    <g transform={`translate(${x} ${y}) scale(${back(kk2) / zl}) rotate(${rot})`}><text textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={s} fill={c} stroke={NEGRO} strokeWidth={s * 0.18} strokeLinejoin="round" paintOrder="stroke" y={s * 0.35}>{txt}</text></g>;
  const lbl = (x: number, y: number, txt: string, kk2: number) => tag(x, y, 54, BLANCO, txt, kk2);
  const pin = (x: number, y: number, kk2: number, c = ROJO, s = 1) => kk2 <= 0 ? null : <g transform={`translate(${x} ${y - (1 - back(kk2)) * 80 / zl}) scale(${s / zl})`}>
    <path d="M0 0 C-30 -40 -34 -60 -34 -76 A34 34 0 0 1 34 -76 C34 -60 30 -40 0 0Z" fill={c} stroke={BLANCO} strokeWidth={5} /><circle cy={-78} r={13} fill={BLANCO} /></g>;
  return <AbsoluteFill style={{ background: "#0b2440" }}>
    <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
      <defs><radialGradient id="mar" cx="50%" cy="45%" r="75%"><stop offset="0%" stopColor="#14507e" /><stop offset="100%" stopColor="#071a30" /></radialGradient>
        <pattern id="olas" width="60" height="30" patternUnits="userSpaceOnUse"><path d="M0 15 q15 -10 30 0 t30 0" fill="none" stroke="#ffffff" strokeOpacity={0.05} strokeWidth={3} /></pattern></defs>
      <rect width={W} height={H} fill="url(#mar)" /><rect width={W} height={H} fill="url(#olas)" transform={`translate(${(t * 8) % 60} 0)`} />
      <g transform={`translate(540 900) scale(${zl}) translate(${-cx} ${-cy})`}>
        {mapa.paises.map((p) => <path key={p.n} d={p.d} fill={relleno(p.n)} stroke={ISLA.includes(p.n) ? BLANCO : "#3b4766"} strokeWidth={ISLA.includes(p.n) ? sw * 1.6 : sw} strokeLinejoin="round" />)}
        {/* escenas */}
        {i === 0 && <>{tag(P.isla[0], P.isla[1] - 110, 70, AMARILLO, "2 PAÍSES · 1 ISLA", ramp(lt, 1.6, 2.0))}{pin(P.sd[0], P.sd[1], ramp(lt, cuando(l, "mío", 3.4), cuando(l, "mío", 3.4) + 0.3), NARANJA, 1.2)}</>}
        {i === 1 && <>{tag(P.cuba[0], P.cuba[1] - 40, 90, BLANCO, "#1 CUBA", ramp(lt, cuando(l, "cuba", 3.8), cuando(l, "cuba", 3.8) + 0.3))}
          {tag(P.isla[0], P.isla[1] + 10, 90, AMARILLO, "#2", ramp(lt, cuando(l, "segunda", 1.4), cuando(l, "segunda", 1.4) + 0.3))}{lbl(P.jamaica[0], P.jamaica[1] + 60, "Jamaica", ramp(lt, 1, 1.3))}{lbl(P.pr[0], P.pr[1] + 60, "Puerto Rico", ramp(lt, 1.2, 1.5))}</>}
        {i === 2 && tag(P.isla[0], P.isla[1] - 20, 84, AMARILLO, `${Math.round(76000 * ease(Math.min(1, lt / 1.6))).toLocaleString("es-ES")} km²`, ramp(lt, 0.2, 0.5))}
        {i === 3 && <>{tag(P.isla[0] + 110, P.isla[1] - 30, 56, BLANCO, "RD ≈ 2/3", rdK)}{tag(P.isla[0] - 230, P.isla[1] + 10, 56, BLANCO, "HAITÍ ≈ 1/3", htK)}</>}
        {i === 4 && <g>{(() => { const m = ramp(lt, cuando(l, "pico", 2.6) - 0.3, cuando(l, "pico", 2.6) + 0.5); return m > 0 && <g transform={`translate(${P.duarte[0]} ${P.duarte[1]}) scale(${1 / zl})`}>
          <path d={`M-110 0 L0 ${-200 * m} L110 0Z`} fill="#6b7280" stroke={BLANCO} strokeWidth={5} /><path d={`M${-36 * m} ${-134 * m} L0 ${-200 * m} L${36 * m} ${-134 * m} L${14 * m} ${-150 * m} L0 ${-130 * m} L${-14 * m} ${-150 * m}Z`} fill={BLANCO} /></g>; })()}
          {tag(P.duarte[0], P.duarte[1] - 290 / zl, 62, AMARILLO, "PICO DUARTE", ramp(lt, cuando(l, "duarte", 3.2), cuando(l, "duarte", 3.2) + 0.3))}
          {tag(P.duarte[0], P.duarte[1] + 80 / zl, 46, BLANCO, "el techo del Caribe", ramp(lt, cuando(l, "duarte", 3.2) + 0.3, cuando(l, "duarte", 3.2) + 0.6))}</g>}
        {i === 5 && <g>{[...Array(60)].map((_, q) => { const a = rnd(q) * 6.28, r = Math.sqrt(rnd(q + 7)) * 1; const kq = ramp(lt, 0.2 + q * 0.025, 0.4 + q * 0.025);
          return kq > 0 && <circle key={q} cx={P.isla[0] + Math.cos(a) * r * 260 - 30} cy={P.isla[1] + Math.sin(a) * r * 80} r={9 * back(kq) / zl * 0.62} fill={BLANCO} />; })}
          {tag(P.isla[0], P.isla[1] - 210, 120, AMARILLO, "👑", ramp(lt, cuando(l, "poblada", 1.2), cuando(l, "poblada", 1.2) + 0.3))}
          {tag(P.isla[0], P.isla[1] + 190, 60, BLANCO, "LA MÁS POBLADA", ramp(lt, cuando(l, "poblada", 1.2) + 0.2, cuando(l, "poblada", 1.2) + 0.5))}</g>}
        {i === 6 && <g>{(() => { const m = ramp(lt, 0.3, 1.4); const [ax, ay] = P.maisi, [bx, by] = P.stnicolas;
          return <g><line x1={ax} y1={ay} x2={lerp(ax, bx, m)} y2={lerp(ay, by, m)} stroke={AMARILLO} strokeWidth={6 / zl} strokeDasharray={`${16 / zl} ${12 / zl}`} />
            {pin(ax, ay, ramp(lt, 0.1, 0.3), CIAN, 0.8)}{pin(bx, by, ramp(lt, 1.3, 1.5), NARANJA, 0.8)}
            {tag((ax + bx) / 2 - 60, (ay + by) / 2 - 70, 70, AMARILLO, "≈ 80 km", ramp(lt, 1.2, 1.5))}
            {(() => { const s = ramp(lt, cuando(l, "azúcar", 4.2) - 0.6, cuando(l, "azúcar", 4.2) + 0.6); return s > 0 && <g transform={`translate(${lerp(bx, ax, s)} ${lerp(by, ay, s) - Math.sin(s * Math.PI) * 30}) scale(${1 / zl})`}>
              <rect x={-34} y={-44} width={68} height={80} rx={8} fill={BLANCO} stroke={NEGRO} strokeWidth={4} /><text y={10} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={18} fill={NEGRO}>AZÚCAR</text></g>; })()}</g>; })()}</g>}
        {i === 7 && <g>{(["sd", "ny", "mia", "mx", "es", "co", "ve", "pr", "bos"] as const).map((n, q) => pin(P[n][0], P[n][1], ramp(lt, 0.5 + q * 0.32, 0.7 + q * 0.32), [NARANJA, CIAN, MAGENTA, AMARILLO, VERDE][q % 5], 1.1))}</g>}
      </g>
      {i === 7 && <T x={540} y={330} s={92} c={AMARILLO} k={ramp(lt, 1.4, 1.8)} rot={-3}>¿DE DÓNDE ERES? 👇</T>}
      {i === 0 && <el autor t={t} x={820} y={2120} escala={1.1} animo={lt > cuando(l, "mío", 3.4) ? "picaro" : "feliz"} l={l} entra={0.1} />}
      <Subs t={t} subs={plan.subs} />
    </svg><Audio src={staticFile(plan.audio)} /></AbsoluteFill>;
};

// ═════════════ 3. FÍSICA: pelotas + melodía ═════════════
type PlanF = { duracion: number; audio: string; inicio: number; gana: number; centro: number[]; radio: number; hueco: number; frames: number[][]; notas: { t: number; i: number; x: number; y: number }[]; voz1: number[]; voz2: number[] };
export const Fisica: React.FC<{ plan: PlanF }> = ({ plan }) => {
  useFuentes(); const f = useCurrentFrame(); const t = f / 30; const fr = plan.frames[Math.min(f, plan.frames.length - 1)];
  const [cx, cy] = plan.centro, R = plan.radio, rot = fr[6]; const gano = t >= plan.gana;
  const a0 = rot + plan.hueco, a1 = rot + 2 * Math.PI; // arco sólido (fuera del hueco)
  const p = (a: number, r = R) => `${cx + Math.cos(a) * r} ${cy + Math.sin(a) * r}`;
  const arco = `M${p(a0)} A${R} ${R} 0 1 1 ${p(a1)}`;
  const golpes = plan.notas.filter((n) => t >= n.t && t < n.t + 0.5);
  const cuenta = (q: number) => plan.notas.filter((n) => n.t <= t && n.i === q).length;
  const sh = plan.notas.filter((n) => t >= n.t && t < n.t + 0.12).length ? 6 : 0;
  const hist = (q: number) => [...Array(8)].map((_, j) => plan.frames[Math.max(0, f - j * 2)]).map((g) => [g[q * 3], g[q * 3 + 1], g[q * 3 + 2]]);
  const tono = ((plan.notas.filter((n) => n.t <= t).length * 37) % 360);
  return <AbsoluteFill style={{ background: NEGRO }}>
    <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
      <Fondo t={t} c1="#1a1036" />
      <g transform={`translate(${(rnd(f) - 0.5) * sh} ${(rnd(f + 3) - 0.5) * sh})`}>
        <circle cx={cx} cy={cy} r={R + 30} fill="none" stroke={`hsl(${tono} 90% 60%)`} strokeWidth={2} opacity={0.3} />
        <path d={arco} fill="none" stroke={`hsl(${tono} 90% 60%)`} strokeWidth={26} strokeLinecap="round" style={{ filter: `drop-shadow(0 0 18px hsl(${tono} 90% 55%))` }} />
        <path d={arco} fill="none" stroke={BLANCO} strokeWidth={6} strokeLinecap="round" opacity={0.8} />
        {golpes.map((n, j) => { const q = (t - n.t) / 0.5; return <circle key={j} cx={n.x} cy={n.y} r={20 + q * 90} fill="none" stroke={n.i === 1 ? COLOR.vale : NARANJA} strokeWidth={8 * (1 - q)} opacity={1 - q} />; })}
        {[0, 1].map((q) => hist(q).map(([x, y, r], j) => j > 0 && <circle key={`${q}${j}`} cx={x} cy={y} r={r * (1 - j * 0.1)} fill={q ? COLOR.vale : NARANJA} opacity={0.18 - j * 0.02} />))}
        {[0, 1].map((q) => { const x = fr[q * 3], y = fr[q * 3 + 1], r = fr[q * 3 + 2]; const quien = q ? "vale" : "autor";
          const animo = gano ? (q ? "feliz" : "enojado") : "sorpresa";
          return y < 2300 && <g key={q}><Avatar quien={quien} x={x} y={y} r={r} t={t} animo={animo} fondo={q ? "#a21caf" : "#c2410c"} /></g>; })}
      </g>
      <T x={540} y={250} s={92} c={AMARILLO} k={ramp(t, 0.2, 0.5)} rot={-2}>¿CUÁL SALE PRIMERO?</T>
      {[0, 1].map((q) => <g key={q}><T x={q ? 800 : 280} y={1480} s={58} c={q ? COLOR.vale : NARANJA} k={1}>{q ? "VALE" : "EL AUTOR"}</T>
        <T x={q ? 800 : 280} y={1570} s={74} k={1}>{String(cuenta(q))}</T></g>)}
      <T x={540} y={1660} s={40} c={GRIS} k={1}>rebotes · cada uno toca una nota</T>
      {gano && <><T x={540} y={430} s={130} c={COLOR.vale} k={ramp(t, plan.gana, plan.gana + 0.3)} rot={-4}>¡GANA VALE!</T>
        {[...Array(40)].map((_, j) => { const q = (t - plan.gana) * (0.5 + rnd(j)) ; return <rect key={j} x={540 + (rnd(j + 2) - 0.5) * 1300 * Math.min(1, q * 2)} y={300 + q * 900 * (0.4 + rnd(j + 5))} width={18} height={30} fill={[NARANJA, CIAN, MAGENTA, AMARILLO][j % 4]} transform={`rotate(${t * 300 + j * 40})`} />; })}
        <T x={540} y={1800} s={70} c={BLANCO} k={ramp(t, plan.gana + 1.6, plan.gana + 1.9)}>¿ACERTASTE? COMENTA 👇</T></>}
    </svg><Audio src={staticFile(plan.audio)} /></AbsoluteFill>;
};

// ═════════════ 4. CHAT DEL ELENCO ═════════════
export const Chat: React.FC<{ plan: PlanV }> = ({ plan }) => {
  useFuentes(); const f = useCurrentFrame(); const t = f / 30;
  const vis = plan.lineas.filter((l) => t >= l.t0 - 0.1);
  const escribiendo = plan.lineas.find((l) => t >= l.t0 - 0.75 && t < l.t0 - 0.1);
  // alto de cada burbuja según líneas de texto
  const lineasDe = (s: string) => { const pal = s.split(" "); const out: string[] = []; let cur = "";
    for (const w of pal) { if ((cur + " " + w).trim().length > 24) { out.push(cur.trim()); cur = w; } else cur += " " + w; } if (cur.trim()) out.push(cur.trim()); return out; };
  const items = vis.map((l) => ({ l, ls: lineasDe(l.texto) })); const alto = (it: { ls: string[] }) => 70 + it.ls.length * 52 + 34;
  const total = items.reduce((s, it) => s + alto(it), 0) + (escribiendo ? 110 : 0);
  const base = 1450; let y = base - total; // las burbujas suben a medida que llegan
  const ultimo = vis[vis.length - 1]; const golpe = plan.golpes.find((g) => t >= g && t < g + 0.3); const sh = golpe ? (1 - (t - golpe) / 0.3) * 14 : 0;
  // personaje que salta a reaccionar
  const POP: Record<number, any> = { 2: "picaro", 4: "serio", 8: "picaro", 10: "enojado", 11: "feliz" };
  const pop = plan.lineas.find((l) => POP[l.id] && t >= l.t0 - 0.2 && t < l.t1 + 0.5);
  return <AbsoluteFill style={{ background: "#0b141a" }}>
    <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
      <g transform={`translate(${(rnd(f) - 0.5) * sh} ${(rnd(f + 1) - 0.5) * sh})`}>
      <rect width={W} height={H} fill="#0b141a" />
      {[...Array(40)].map((_, i) => <text key={i} x={rnd(i) * 1080} y={rnd(i + 3) * 1920} fontSize={40} opacity={0.05} fill={BLANCO}>{["🍿", "⭐", "🎬", "💬"][i % 4]}</text>)}
      {items.map((it) => { const { l, ls } = it; const yo = l.quien === "autor"; const h = alto(it) - 34; const w = Math.max(...ls.map((s) => s.length)) * 30 + 70;
        const k = back(ramp(t, l.t0 - 0.12, l.t0 + 0.12)); const x = yo ? 1040 - w : 170; const yy = y; y += alto(it);
        const leyendo = t >= l.t0 && t < l.t1;
        return <g key={l.id} transform={`translate(${x + (yo ? w : 0)} ${yy}) scale(${k}) translate(${-(yo ? w : 0)} 0)`}>
          {!yo && <g transform="translate(-30 0)"><Avatar quien={l.quien} x={-55} y={h - 45} r={48} t={t} animo={leyendo ? "feliz" : "neutral"} habla={leyendo ? l.palabras.map((p) => [p.t0, p.t1, p.w]) : undefined} /></g>}
          <rect width={w} height={h} rx={28} fill={yo ? "#7c2d12" : "#202c33"} stroke={leyendo ? COLOR[l.quien] : "none"} strokeWidth={5} />
          {!yo && <text x={30} y={46} fontFamily="Fredoka" fontWeight={700} fontSize={34} fill={COLOR[l.quien]}>{NOMBRE[l.quien]}</text>}
          {ls.map((s, j) => <text key={j} x={30} y={(yo ? 58 : 100) + j * 52} fontFamily="Fredoka" fontWeight={600} fontSize={44} fill={BLANCO}>{s}</text>)}
          {l.id === 8 && t > plan.lineas[8].t0 - 0.4 && <g transform={`translate(${w - 20} ${h}) scale(${back(ramp(t, plan.lineas[8].t0 - 0.4, plan.lineas[8].t0 - 0.1))})`}><circle r={34} fill="#202c33" stroke="#0b141a" strokeWidth={6} /><text y={14} textAnchor="middle" fontSize={38}>😂</text></g>}
        </g>; })}
      {escribiendo && <g transform={`translate(120 ${y + 10})`}><rect width={300} height={84} rx={42} fill="#202c33" />
        <text x={30} y={54} fontFamily="Fredoka" fontWeight={600} fontSize={30} fill={COLOR[escribiendo.quien]}>{NOMBRE[escribiendo.quien]}</text>
        {[0, 1, 2].map((d) => <circle key={d} cx={190 + d * 30} cy={44 - Math.max(0, Math.sin(t * 10 - d)) * 10} r={10} fill={GRIS} />)}</g>}
      {/* barra superior del grupo */}
      <rect width={W} height={300} fill="#1f2c34" />
      {["autor", "vale", "profe", "turbo"].map((q, j) => <Avatar key={q} quien={q} x={110 + j * 70} y={190} r={44} t={t} animo="feliz" />)}
      <text x={420} y={180} fontFamily="Fredoka" fontWeight={700} fontSize={56} fill={BLANCO}>Trendverso 🍿</text>
      <text x={420} y={232} fontFamily="Fredoka" fontWeight={600} fontSize={32} fill={GRIS}>{escribiendo ? `${NOMBRE[escribiendo.quien]} está escribiendo…` : "el autor, Vale, Profe, Turbo"}</text>
      <rect y={1560} width={W} height={360} fill="#0b141a" />
      <rect x={40} y={1600} width={860} height={100} rx={50} fill="#202c33" /><text x={90} y={1664} fontFamily="Fredoka" fontWeight={600} fontSize={38} fill={GRIS}>Mensaje</text>
      <circle cx={980} cy={1650} r={50} fill={NARANJA} /><path d="M960 1625 L1010 1650 L960 1675 L968 1650Z" fill={BLANCO} />
      {/* reacción del personaje */}
      {pop && (() => { const k = ramp(t, pop.t0 - 0.2, pop.t0 + 0.15) * (1 - ramp(t, pop.t1 + 0.2, pop.t1 + 0.5));
        return <g transform={`translate(0 ${(1 - back(k)) * 700})`}><Personaje {...LOOKS[pop.quien]} {...TV} t={t} x={pop.quien === "autor" ? 190 : 900} y={2200} escala={1.0} mira={pop.quien === "autor" ? 1 : -1}
          animo={POP[pop.id]} habla={pop.palabras.map((p) => [p.t0, p.t1, p.w] as [number, number, string])} reacciones={pop.id === 10 ? [{ t: pop.t0, tipo: "!" }] : pop.id === 8 ? [{ t: pop.t0 + 0.6, tipo: "risa" }] : undefined} /></g>; })()}
      </g>
    </svg><Audio src={staticFile(plan.audio)} /></AbsoluteFill>;
};
