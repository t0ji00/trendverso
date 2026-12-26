// Animador "TINTA": caricatura retro dibujada a pluma, escena por escena, todo en código (cero imágenes de IA).
// Reglas fijas: tinta 3-5 px #170b08 que "hierve" (cambia cada 2 cuadros, 3 variantes), 5 colores por video,
// papel viejo con grano y viñeta, la cámara nunca se detiene, transiciones de látigo de 5 cuadros,
// caras que cambian cada 0,3-0,8 s, subtítulos amarillos de 1-3 palabras.
import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame, continueRender, delayRender } from "remotion";

const TINTA = "#170b08", PAPEL = "#efe2c4", PAPEL2 = "#e2cfa6", OCRE = "#d39b3a", ROJO = "#b5442c", OLIVA = "#6b7a4a", CIELO = "#cfdcc8", KAKI = "#b9a06a";
const EMU = "#6a5948", EMU2 = "#4d3f33", PIEL = "#e8b98f";
const W = 1080, H = 1920;
const ink = { stroke: TINTA, strokeWidth: 4.5, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
const rnd = (n: number) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const ease = (k: number) => (k <= 0 ? 0 : k >= 1 ? 1 : k * k * (3 - 2 * k));
const back = (k: number) => { k = Math.min(1, Math.max(0, k)); const c = 1.7; return 1 + (c + 1) * Math.pow(k - 1, 3) + c * Math.pow(k - 1, 2); };
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const ramp = (t: number, a: number, b: number) => ease((t - a) / (b - a));

type Esc = { id: number; a: number; b: number; t0: number; t1: number; palabras: { w: string; t0: number; t1: number }[] };
type Plan = { duracion: number; audio: string; escenas: Esc[]; subs: { t0: number; t1: number; txt: string }[]; golpes: number[] };
const cuando = (e: Esc, w: string, def = 0) => { const p = e.palabras.find((q) => q.w.toLowerCase().replace(/[^a-záéíóúñü0-9]/g, "").startsWith(w)); return p ? p.t0 - e.a : def; };

// ───────────── piezas de dibujo ─────────────
let FRAME = 0;
const Ojo: React.FC<{ x: number; y: number; r?: number; modo?: string; mira?: number }> = ({ x, y, r = 11, modo = "normal", mira = 0 }) => {
  if ((modo === "normal" || modo === "enojo") && (FRAME + Math.round(x * 7 + y)) % 75 < 3) modo = "cerrado";
  if (modo === "cerrado") return <path d={`M${x - r} ${y} Q${x} ${y + r * 0.7} ${x + r} ${y}`} fill="none" {...ink} />;
  if (modo === "feliz") return <path d={`M${x - r} ${y + 3} Q${x} ${y - r} ${x + r} ${y + 3}`} fill="none" {...ink} />;
  const k = modo === "susto" ? 1.45 : 1; const pr = modo === "susto" ? r * 0.28 : r * 0.5;
  return <g><circle cx={x} cy={y} r={r * k} fill="#fff" {...ink} strokeWidth={3.5} /><circle cx={x + mira * r * 0.35} cy={y + (modo === "calma" ? r * 0.25 : 0)} r={pr} fill={TINTA} />
    {modo === "calma" && <path d={`M${x - r * k} ${y - 1} L${x + r * k} ${y - 1}`} {...ink} strokeWidth={4} />}
    {modo === "enojo" && <path d={`M${x - r * 1.3} ${y - r * 1.5} L${x + r} ${y - r * 0.8}`} {...ink} strokeWidth={5} />}</g>;
};

// Emú caricatura: cuerpo de plumas, cuello largo, cabeza azulada, patas de tres dedos.
const Emu: React.FC<{ x: number; y: number; s?: number; f?: number; fase?: number; picar?: number; ojo?: string; mira?: number; salto?: number; boca?: number; giro?: number }> =
  ({ x, y, s = 1, f = 1, fase = 0, picar = 0, ojo = "normal", mira = 1, salto = 0, boca = 0, giro = 0 }) => {
  const paso = Math.sin(fase), paso2 = Math.sin(fase + Math.PI);
  const cuelloX = 62 + picar * 85, cuelloY = -300 + picar * 270;
  const pata = (ph: number, dx: number) => {
    const fy = -Math.max(0, ph) * 18, fx = ph * 26;
    return <g><path d={`M${dx} -70 L${dx + 10 + fx * 0.3} -35 L${dx + fx} ${fy}`} fill="none" stroke={TINTA} strokeWidth={9} strokeLinecap="round" strokeLinejoin="round" />
      <path d={`M${dx} -70 L${dx + 10 + fx * 0.3} -35 L${dx + fx} ${fy}`} fill="none" stroke="#8b7b5b" strokeWidth={3.5} strokeLinecap="round" strokeLinejoin="round" />
      <path d={`M${dx + fx - 14} ${fy + 2} L${dx + fx + 16} ${fy + 2} M${dx + fx} ${fy} L${dx + fx + 6} ${fy + 3}`} {...ink} strokeWidth={4} /></g>;
  };
  return (
    <g transform={`translate(${x} ${y - salto}) scale(${s * f} ${s}) rotate(${giro})`}>
      <ellipse cx={0} cy={4} rx={70} ry={10} fill={TINTA} opacity={0.18} transform={`translate(0 ${salto / s})`} />
      {pata(paso, -18)}{pata(paso2, 14)}
      {/* cuerpo */}
      <path d="M-78 -110 C-95 -160 -40 -195 15 -185 C60 -178 85 -150 70 -112 C60 -82 20 -66 -20 -68 C-55 -70 -70 -88 -78 -110Z" fill={EMU} {...ink} />
      {[0, 1, 2, 3, 4, 5].map((i) => <path key={i} d={`M${-60 + i * 22} ${-160 + (i % 2) * 14} q10 18 -4 34`} fill="none" stroke={EMU2} strokeWidth={4} strokeLinecap="round" />)}
      <path d="M-78 -110 q-24 6 -30 -10 q14 -2 22 -18" fill={EMU} {...ink} />
      {/* cuello */}
      <path d={`M48 -165 Q${cuelloX * 0.7} ${(cuelloY - 165) / 2} ${cuelloX} ${cuelloY}`} fill="none" stroke={TINTA} strokeWidth={26} strokeLinecap="round" />
      <path d={`M48 -165 Q${cuelloX * 0.7} ${(cuelloY - 165) / 2} ${cuelloX} ${cuelloY}`} fill="none" stroke="#6f8796" strokeWidth={17} strokeLinecap="round" />
      {/* cabeza */}
      <g transform={`translate(${cuelloX} ${cuelloY}) rotate(${picar * 40})`}>
        <ellipse cx={8} cy={-6} rx={24} ry={19} fill="#7d97a6" {...ink} />
        <path d={`M26 -8 L52 ${-4 + boca * 6} L28 ${2 + boca * 10}`} fill={OCRE} {...ink} strokeWidth={4} />
        {boca > 0.2 && <path d="M28 -2 L48 2" {...ink} strokeWidth={3} />}
        <Ojo x={12} y={-11} r={7.5} modo={ojo} mira={mira} />
        <path d="M-6 -24 q4 -12 10 -2 q4 -12 10 0" fill="none" {...ink} strokeWidth={3.5} />
      </g>
    </g>
  );
};

// Soldado australiano de 1932: sombrero de ala doblada, uniforme caqui, nariz grande.
const Soldado: React.FC<{ x: number; y: number; s?: number; f?: number; cara?: string; pose?: string; t?: number; bigote?: boolean; mira?: number }> =
  ({ x, y, s = 1, f = 1, cara = "serio", pose = "firme", t = 0, bigote = false, mira = 1 }) => {
  const brazoD = pose === "saludo" ? "M30 -205 Q70 -235 40 -275" : pose === "apunta" ? "M30 -205 Q80 -200 110 -185" : pose === "jala" ? `M30 -205 Q75 -190 ${95 + Math.sin(t * 30) * 6} -175` : pose === "binoculares" ? "M30 -205 Q60 -230 30 -262" : "M30 -205 Q45 -160 40 -125";
  const brazoI = pose === "binoculares" ? "M-30 -205 Q-10 -235 8 -262" : pose === "apunta" || pose === "jala" ? "M-30 -205 Q20 -185 70 -180" : "M-30 -205 Q-45 -160 -40 -125";
  const ojos = cara === "susto" ? "susto" : cara === "feliz" ? "feliz" : cara === "enojo" ? "enojo" : "normal";
  return (
    <g transform={`translate(${x} ${y}) scale(${s * f} ${s})`}>
      <ellipse cx={0} cy={4} rx={60} ry={10} fill={TINTA} opacity={0.18} />
      {/* piernas y botas */}
      <path d="M-22 -110 L-24 -14 M22 -110 L24 -14" stroke={TINTA} strokeWidth={30} strokeLinecap="round" />
      <path d="M-22 -110 L-24 -14 M22 -110 L24 -14" stroke={KAKI} strokeWidth={21} strokeLinecap="round" />
      <path d="M-46 -2 Q-44 -26 -14 -24 L-8 -2Z M8 -2 L12 -24 Q42 -26 46 -2Z" fill="#3b2a1c" {...ink} strokeWidth={3.5} />
      {/* cuerpo */}
      <path d="M-46 -215 Q0 -240 46 -215 L40 -110 Q0 -98 -40 -110Z" fill={KAKI} {...ink} />
      <path d="M0 -228 L0 -105 M-40 -150 L40 -150" {...ink} strokeWidth={3} />
      {[-180, -160, -135].map((yy) => <circle key={yy} cx={8} cy={yy} r={3.5} fill={OCRE} stroke={TINTA} strokeWidth={2} />)}
      {/* brazos */}
      <path d={brazoI} fill="none" stroke={TINTA} strokeWidth={24} strokeLinecap="round" /><path d={brazoI} fill="none" stroke={KAKI} strokeWidth={15} strokeLinecap="round" />
      <path d={brazoD} fill="none" stroke={TINTA} strokeWidth={24} strokeLinecap="round" /><path d={brazoD} fill="none" stroke={KAKI} strokeWidth={15} strokeLinecap="round" />
      {pose === "binoculares" && <g><rect x={-6} y={-292} width={22} height={34} rx={6} fill="#2b2b2b" {...ink} strokeWidth={3} /><rect x={20} y={-292} width={22} height={34} rx={6} fill="#2b2b2b" {...ink} strokeWidth={3} /></g>}
      {/* cabeza */}
      <g transform="translate(0 -268)">
        <path d="M-34 0 Q-38 -46 0 -48 Q38 -46 34 0 Q30 34 0 36 Q-30 34 -34 0Z" fill={PIEL} {...ink} />
        <path d={`M${6 * mira} -6 Q${30 * mira} 8 ${8 * mira} 16`} fill={PIEL} {...ink} strokeWidth={4} />
        {pose !== "binoculares" && <><Ojo x={-12} y={-14} r={8} modo={ojos} mira={mira} /><Ojo x={14} y={-14} r={8} modo={ojos} mira={mira} /></>}
        {bigote ? <path d="M-22 22 Q-8 12 0 20 Q8 12 22 22 Q10 30 0 24 Q-10 30 -22 22Z" fill="#5a3a22" {...ink} strokeWidth={3} />
          : <path d={cara === "susto" ? "M-8 24 Q0 36 8 24 Q0 18 -8 24Z" : cara === "feliz" ? "M-12 20 Q0 32 12 20" : cara === "enojo" ? "M-10 26 Q0 20 10 26" : "M-9 24 L9 24"} fill={cara === "susto" ? TINTA : "none"} {...ink} strokeWidth={4} />}
        {cara === "sudor" || cara === "susto" ? <path d="M40 -30 q8 14 0 20 q-8 -6 0 -20Z" fill="#9fd3e8" {...ink} strokeWidth={3} /> : null}
        {/* sombrero de ala doblada (slouch hat) */}
        <path d="M-62 -34 Q0 -52 62 -34 Q40 -22 0 -26 Q-40 -22 -62 -34Z" fill={OLIVA} {...ink} />
        <path d="M-34 -36 Q-30 -82 0 -82 Q30 -82 34 -36Z" fill={OLIVA} {...ink} />
        <path d="M-34 -42 L34 -42" stroke={OCRE} strokeWidth={7} /><path d="M-62 -34 Q-70 -62 -40 -70" fill={OLIVA} {...ink} />
      </g>
    </g>
  );
};

// Ametralladora Lewis: cañón con camisa, cargador redondo arriba, bípode.
const Lewis: React.FC<{ x: number; y: number; s?: number; rot?: number; fogon?: number; humo?: number }> = ({ x, y, s = 1, rot = 0, fogon = 0, humo = 0 }) => (
  <g transform={`translate(${x} ${y}) scale(${s}) rotate(${rot})`}>
    <path d="M-10 0 L-30 60 M10 0 L30 60" {...ink} strokeWidth={6} />
    <rect x={-120} y={-22} width={260} height={30} rx={12} fill="#4a4a42" {...ink} />
    {[...Array(9)].map((_, i) => <path key={i} d={`M${-90 + i * 26} -22 L${-90 + i * 26} 8`} stroke={TINTA} strokeWidth={2.5} />)}
    <rect x={140} y={-12} width={60} height={10} rx={4} fill="#333" {...ink} strokeWidth={3} />
    <ellipse cx={-30} cy={-40} rx={58} ry={14} fill="#5c5c52" {...ink} /><ellipse cx={-30} cy={-44} rx={20} ry={5} fill="#333" />
    <path d="M-120 -10 L-190 6 L-186 34 L-118 10Z" fill="#7a5532" {...ink} />
    {fogon > 0 && <path d={`M205 -7 l${40 * fogon} -24 l-10 18 l${44 * fogon} 6 l-44 8 l10 18Z`} fill={OCRE} {...ink} strokeWidth={3} />}
    {humo > 0 && [0, 1, 2].map((i) => <circle key={i} cx={210 + i * 22 * humo} cy={-20 - i * 30 * humo} r={12 + i * 8 * humo} fill="#d9d2c2" {...ink} strokeWidth={3} opacity={1 - humo * 0.7} />)}
  </g>
);

const Camion: React.FC<{ x: number; y: number; s?: number; rueda?: number }> = ({ x, y, s = 1, rueda = 0 }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <ellipse cx={0} cy={8} rx={250} ry={14} fill={TINTA} opacity={0.18} />
    <path d="M-240 -60 L120 -60 L120 -20 L-240 -20Z" fill="#7c6a45" {...ink} />
    {[...Array(6)].map((_, i) => <path key={i} d={`M${-230 + i * 60} -60 L${-230 + i * 60} -20`} stroke={TINTA} strokeWidth={3} />)}
    <path d="M120 -20 L120 -130 L200 -130 Q240 -110 245 -60 L250 -20Z" fill={OLIVA} {...ink} />
    <rect x={140} y={-118} width={50} height={40} rx={6} fill={CIELO} {...ink} strokeWidth={3.5} />
    <path d="M-240 -20 L250 -20" {...ink} strokeWidth={6} />
    {[-170, 170].map((cx) => <g key={cx} transform={`translate(${cx} -10) rotate(${rueda})`}>
      <circle r={40} fill="#2a2420" {...ink} /><circle r={16} fill={KAKI} {...ink} strokeWidth={3} />
      {[0, 60, 120].map((a) => <path key={a} d="M0 -16 L0 -36" transform={`rotate(${a})`} stroke={KAKI} strokeWidth={5} />)}</g>)}
  </g>
);

const Trigo: React.FC<{ y0: number; t: number; filas?: number; seed?: number; alto?: number }> = ({ y0, t, filas = 3, seed = 1, alto = 120 }) => (
  <g>{[...Array(filas)].map((_, r) => <g key={r}>{[...Array(22)].map((_, i) => {
    const x = i * 52 + rnd(i + r * 30 + seed) * 30 - 20, y = y0 + r * 70, h = alto * (0.8 + rnd(i * 3 + r) * 0.4) * (1 + r * 0.15);
    const sw = Math.sin(t * 2 + i * 0.7 + r) * 10;
    return <g key={i}><path d={`M${x} ${y} Q${x + sw * 0.5} ${y - h / 2} ${x + sw} ${y - h}`} fill="none" stroke={TINTA} strokeWidth={4} />
      <ellipse cx={x + sw} cy={y - h - 14} rx={9} ry={20} fill={OCRE} {...ink} strokeWidth={3} transform={`rotate(${sw} ${x + sw} ${y - h - 14})`} /></g>;
  })}</g>)}</g>
);

const Colinas: React.FC<{ y: number; c?: string; c2?: string }> = ({ y, c = "#c9b57e", c2 = "#b39e66" }) => (
  <g><path d={`M-100 ${y} Q200 ${y - 140} 520 ${y - 30} Q820 ${y - 170} 1200 ${y - 40} L1200 2100 L-100 2100Z`} fill={c2} {...ink} />
    <path d={`M-100 ${y + 90} Q300 ${y - 20} 640 ${y + 70} Q900 ${y + 10} 1200 ${y + 60} L1200 2100 L-100 2100Z`} fill={c} {...ink} /></g>
);
const Sol: React.FC<{ x: number; y: number; t: number; r?: number; c?: string }> = ({ x, y, t, r = 90, c = "#f2c45a" }) => (
  <g transform={`translate(${x} ${y})`}><g transform={`rotate(${t * 12})`}>{[...Array(12)].map((_, i) => <path key={i} d={`M0 ${-r - 18} L0 ${-r - 58}`} transform={`rotate(${i * 30})`} {...ink} strokeWidth={5} />)}</g>
    <circle r={r} fill={c} {...ink} /></g>
);
const Nube: React.FC<{ x: number; y: number; s?: number }> = ({ x, y, s = 1 }) => (
  <path transform={`translate(${x} ${y}) scale(${s})`} d="M-90 20 Q-110 -20 -60 -24 Q-50 -64 0 -54 Q40 -80 70 -40 Q120 -40 100 20Z" fill="#f7efdc" {...ink} />
);
const Polvo: React.FC<{ x: number; y: number; k: number; n?: number }> = ({ x, y, k, n = 6 }) => k <= 0 || k >= 1 ? null : (
  <g opacity={1 - k}>{[...Array(n)].map((_, i) => { const a = Math.PI * (0.1 + 0.8 * i / (n - 1)); const r = 30 + k * 160;
    return <circle key={i} cx={x + Math.cos(a) * r * (i % 2 ? 1 : -1)} cy={y - Math.sin(a) * r * 0.4} r={22 * (1 - k * 0.4)} fill="#e6dac2" {...ink} strokeWidth={3} />; })}</g>
);
const Cartel: React.FC<{ x: number; y: number; texto: string; k: number; rot?: number; c?: string; tam?: number; ancho?: number }> = ({ x, y, texto, k, rot = -4, c = CREMAC, tam = 78, ancho }) => {
  if (k <= 0) return null; const s = back(k); const w = ancho ?? texto.length * tam * 0.62 + 70;
  return <g transform={`translate(${x} ${y}) rotate(${rot}) scale(${s})`}>
    <rect x={-w / 2 + 8} y={-tam * 0.8 + 8} width={w} height={tam * 1.6} rx={10} fill={TINTA} />
    <rect x={-w / 2} y={-tam * 0.8} width={w} height={tam * 1.6} rx={10} fill={c} {...ink} />
    <text x={0} y={tam * 0.35} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={tam} fill={TINTA}>{texto}</text></g>;
};
const CREMAC = "#f6ecd4";

// ───────────── escenas ─────────────
type SceneProps = { t: number; e: Esc; f: number };
const S1: React.FC<SceneProps> = ({ t, e }) => {
  const tPerdio = cuando(e, "perdió", 4.8), tPaj = cuando(e, "pájaros", 4.0);
  const emuIn = ramp(t, tPaj - 0.3, tPaj + 0.2);
  return <g>
    <rect width={W} height={H} fill={CIELO} /><Sol x={820} y={420} t={t} /><Nube x={250} y={380} s={1.2} /><Nube x={700} y={640} s={0.8} />
    <Colinas y={1250} />
    <Cartel x={540} y={330} texto="1932" k={ramp(t, 0.4, 0.9)} tam={130} c={OCRE} />
    <g transform={`translate(0 ${lerp(900, 0, emuIn)})`}><Emu x={790} y={1560} s={2.6} f={-1} ojo={t > tPerdio ? "feliz" : "normal"} mira={-1} picar={t > tPerdio ? 0.15 : 0} boca={t > tPerdio ? 1 : 0} /></g>
    <Soldado x={300} y={1560} s={2.3} pose={t < tPaj ? "saludo" : "firme"} cara={t > tPerdio ? "susto" : t > tPaj ? "sudor" : "serio"} mira={t > tPaj ? 1 : 0} />
    <Cartel x={540} y={600} texto="¡GUERRA!" k={ramp(t, 2.5, 3.0)} rot={5} c={ROJO} tam={100} />
  </g>;
};
const S2: React.FC<SceneProps> = ({ t }) => (
  <g>
    <rect width={W} height={H} fill={CIELO} /><Sol x={180} y={360} t={t} r={70} /><Nube x={760} y={420} />
    <Colinas y={1000} c="#d8c48a" c2="#c4ad70" />
    <Trigo y0={1180} t={t} filas={2} seed={3} alto={110} />
    {[...Array(7)].map((_, i) => { const x = 110 + i * 150 + rnd(i) * 40, y = 1230 + (i % 2) * 150; const pic = (Math.sin(t * 5 + i * 1.7) + 1) / 2;
      return <Emu key={i} x={x} y={y} s={1.0 + (i % 2) * 0.35} f={i % 3 ? 1 : -1} picar={pic} ojo={pic > 0.8 ? "feliz" : "normal"} />; })}
    <Trigo y0={1560} t={t} filas={1} seed={9} alto={190} />
    <g transform={`translate(${lerp(-200, 0, ramp(t, 1.5, 2.2))} 0)`}>
      <Soldado x={150} y={1680} s={2.0} cara="enojo" pose="firme" />
    </g>
    <Cartel x={540} y={330} texto="≈ 20.000" k={ramp(t, 0.6, 1.1)} c={OCRE} tam={110} />
  </g>
);
const S3: React.FC<SceneProps> = ({ t, e }) => {
  const tTres = cuando(e, "tres", 2.5), tDos = cuando(e, "dos", 3.3), tDiez = cuando(e, "diez", 4.2);
  const llega = ramp(t, 0, 1.6); const tx = lerp(-700, 0, llega);
  return <g>
    <rect width={W} height={H} fill={CIELO} /><Nube x={300} y={300} /><Nube x={850} y={520} s={0.7} />
    <Colinas y={1150} />
    <path d="M-50 1500 L1150 1440 L1150 1620 L-50 1680Z" fill="#cdb98a" {...ink} />
    <g transform={`translate(${tx} 0)`}>
      <Polvo x={80} y={1540} k={(t * 1.3) % 1} />
      <Camion x={540} y={1540} s={1.95} rueda={t * 400} />
      {[0, 1, 2].map((i) => <g key={i} transform={`translate(0 ${t > tTres + i * 0.12 ? 0 : 40})`}><Soldado x={180 + i * 170} y={1440} s={1.25} cara={i === 1 ? "feliz" : "serio"} pose={i === 0 ? "saludo" : "firme"} bigote={i === 0} /></g>)}
      {t > tDos && <><Lewis x={760} y={1370} s={0.7} rot={-8} /><Lewis x={880} y={1270} s={0.55} rot={-14} /></>}
    </g>
    <Cartel x={250} y={420} texto="×3" k={ramp(t, tTres, tTres + 0.35)} c={KAKI} tam={110} />
    <Cartel x={560} y={560} texto="×2" k={ramp(t, tDos, tDos + 0.35)} rot={6} c="#a7a59a" tam={110} />
    <Cartel x={540} y={780} texto="10.000 BALAS" k={ramp(t, tDiez, tDiez + 0.35)} rot={-3} c={OCRE} tam={86} />
  </g>;
};
const S4: React.FC<SceneProps> = ({ t, e }) => {
  const tTrabo = cuando(e, "trabó", 2.3); const tCam = cuando(e, "caminando", 4.5);
  const disparo = t > 1.0 && t < tTrabo; const fog = disparo ? (Math.floor(t * 15) % 2) : 0;
  const humo = ramp(t, tTrabo, tTrabo + 1.2);
  const vanse = ramp(t, tTrabo + 0.6, e.b - e.a);
  return <g>
    <rect width={W} height={H} fill={CIELO} /><Colinas y={900} c="#d8c48a" c2="#c4ad70" />
    {[0, 1, 2, 3].map((i) => <Emu key={i} x={600 + i * 130 + vanse * 600} y={1060 + (i % 2) * 50} s={0.8} f={1} fase={vanse * 30 + i} ojo={t > tTrabo ? "calma" : "normal"} mira={-1} />)}
    <path d="M-50 1350 L1150 1300 L1150 2000 L-50 2000Z" fill="#cdb98a" {...ink} />
    <Lewis x={500} y={1330} s={1.6} rot={-6} fogon={fog} humo={humo} />
    <Soldado x={190} y={1620} s={2.2} pose={t < tTrabo ? "apunta" : "jala"} t={t} cara={t > tTrabo ? "susto" : "enojo"} />
    <Cartel x={720} y={640} texto="¡CLIC!" k={ramp(t, tTrabo, tTrabo + 0.3)} rot={8} c={CREMAC} tam={96} />
    <Cartel x={540} y={360} texto="SE TRABÓ" k={ramp(t, tTrabo + 0.4, tTrabo + 0.8)} rot={-5} c={ROJO} tam={92} />
    {t > tCam - 0.4 && <Cartel x={790} y={880} texto="chao 👋" k={ramp(t, tCam - 0.4, tCam)} rot={4} c={CREMAC} tam={58} />}
  </g>;
};
const S5: React.FC<SceneProps> = ({ t, e }) => {
  const dur = e.b - e.a; const cuenta = Math.round(2500 * ease(Math.min(1, t / (dur * 0.65))));
  const dia = 1 + Math.min(5, Math.floor(t / (dur * 0.55) * 6));
  return <g>
    <rect width={W} height={H} fill="#d9c79c" />
    {/* calendario */}
    <g transform="translate(540 430) rotate(-3)">
      <rect x={-170} y={-150} width={340} height={300} rx={14} fill={CREMAC} {...ink} /><rect x={-170} y={-150} width={340} height={80} rx={14} fill={ROJO} {...ink} />
      <text x={0} y={-95} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={48} fill={CREMAC}>DÍA</text>
      <text x={0} y={90} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={170} fill={TINTA}>{dia}</text>
    </g>
    {/* montaña de casquillos */}
    {[...Array(Math.min(70, Math.floor(cuenta / 36)))].map((_, i) => { const r = rnd(i), r2 = rnd(i + 99); const col = Math.floor(r * 14); const fila = Math.floor(i / 14);
      return <g key={i} transform={`translate(${250 + col * 42 + r2 * 10} ${1560 - fila * 34 - Math.abs(col - 7) * -6}) rotate(${(r2 - 0.5) * 120})`}>
        <rect x={-9} y={-24} width={18} height={44} rx={4} fill={OCRE} {...ink} strokeWidth={3} /></g>; })}
    <text x={540} y={1060} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={170} fill={OCRE} stroke={TINTA} strokeWidth={8} paintOrder="stroke">{cuenta.toLocaleString("es-ES")}</text>
    <text x={540} y={1150} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={64} fill={TINTA}>balas</text>
    <Emu x={860} y={1600} s={1.3} f={-1} ojo="calma" mira={-1} fase={t * 6} picar={0.1} />
    <Cartel x={540} y={1300} texto="emús caídos: poquísimos" k={ramp(t, dur * 0.62, dur * 0.72)} rot={3} c={CREMAC} tam={54} />
  </g>;
};
const S6: React.FC<SceneProps> = ({ t, e }) => {
  const tTanque = cuando(e, "tanques", 3.0); const burbuja = ramp(t, tTanque - 0.6, tTanque);
  return <g>
    <rect width={W} height={H} fill={CIELO} /><Colinas y={1300} />
    <Soldado x={300} y={1620} s={2.6} pose="binoculares" bigote cara="serio" />
    <Cartel x={330} y={700} texto="MAYOR MEREDITH" k={ramp(t, 0.8, 1.2)} rot={-2} c={KAKI} tam={46} />
    {burbuja > 0 && <g transform={`translate(640 520) scale(${back(burbuja) * 1.12})`}>
      <circle cx={-260} cy={460} r={18} fill="#fff" {...ink} /><circle cx={-210} cy={390} r={28} fill="#fff" {...ink} />
      <path d="M-300 0 Q-330 -260 0 -270 Q330 -260 300 0 Q330 260 0 270 Q-330 260 -300 0Z" fill="#fff" {...ink} />
      {/* emú-tanque */}
      <g transform="translate(-10 120) scale(1.05)">
        <path d="M-200 0 Q-210 -70 -150 -80 L160 -80 Q215 -70 205 0 Q200 40 150 44 L-150 44 Q-200 40 -200 0Z" fill="#7a7a68" {...ink} />
        {[...Array(8)].map((_, i) => <circle key={i} cx={-160 + i * 46} cy={-18} r={18} fill="#4a4a40" {...ink} strokeWidth={3} transform={`rotate(${t * 200} ${-160 + i * 46} -18)`} />)}
        <g transform="translate(0 -40)"><Emu x={0} y={0} s={0.9} ojo="enojo" mira={1} /></g>
        <rect x={-40} y={-150} width={40} height={16} fill="#555" {...ink} strokeWidth={3} />
      </g>
    </g>}
  </g>;
};
const S7: React.FC<SceneProps> = ({ t, e }) => {
  const t986 = cuando(e, "novecientos", 1.0); const tDiez = cuando(e, "diez", 3.2);
  const golpe = ramp(t, t986, t986 + 0.25);
  return <g>
    <rect width={W} height={H} fill="#2f3a2c" />
    {/* pizarra */}
    <rect x={70} y={300} width={940} height={1240} rx={18} fill="#344232" stroke="#5b3a22" strokeWidth={28} />
    <text x={540} y={470} textAnchor="middle" fontFamily="Fredoka" fontWeight={600} fontSize={64} fill="#e8e4d4" opacity={0.9}>INFORME FINAL</text>
    {golpe > 0 && <g transform={`translate(540 800) scale(${back(golpe)}) rotate(-4)`}>
      <text x={0} y={0} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={260} fill="#f2e9d2">986</text>
      <text x={0} y={100} textAnchor="middle" fontFamily="Fredoka" fontWeight={600} fontSize={70} fill="#f2e9d2">emús</text></g>}
    {t > tDiez && [...Array(10)].map((_, i) => { const k = ramp(t, tDiez + i * 0.06, tDiez + i * 0.06 + 0.2);
      return <g key={i} transform={`translate(${170 + i * 82} ${1180 - (1 - k) * 60}) rotate(${-10 + i * 2})`} opacity={k}>
        <rect x={-14} y={-60} width={28} height={110} rx={12} fill={OCRE} stroke="#f2e9d2" strokeWidth={4} /><path d="M-14 -40 Q0 -90 14 -40" fill="#c9c2b0" stroke="#f2e9d2" strokeWidth={4} /></g>; })}
    <text x={540} y={1400} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={84} fill={OCRE} opacity={ramp(t, tDiez + 0.7, tDiez + 1)}>= 1 emú</text>
  </g>;
};
const S8: React.FC<SceneProps> = ({ t, e }) => {
  const tDom = cuando(e, "dominó", 2.6); const golpe = ramp(t, tDom - 0.15, tDom + 0.05);
  return <g>
    <rect width={W} height={H} fill="#e7c98f" />
    {/* mesa de dominó */}
    <path d="M60 1250 L1020 1250 L1080 1500 L0 1500Z" fill="#3f6b4a" {...ink} />
    <path d="M0 1500 L1080 1500 L1080 1560 L0 1560Z" fill="#6b4a2c" {...ink} />
    {[...Array(6)].map((_, i) => <g key={i} transform={`translate(${260 + i * 95} ${1360 + (i % 2) * 20}) rotate(${(i % 2) * 90})`}>
      <rect x={-24} y={-48} width={48} height={96} rx={8} fill="#fffaf0" {...ink} strokeWidth={3.5} /><path d="M-24 0 L24 0" {...ink} strokeWidth={3} />
      {[...Array(1 + (i % 4))].map((_, j) => <circle key={j} cx={-10 + (j % 2) * 20} cy={-34 + Math.floor(j / 2) * 14} r={5} fill={TINTA} />)}</g>)}
    {/* el tío */}
    <g transform={`translate(300 1270)`}>
      <Soldado x={0} y={0} s={2.0} cara={golpe > 0.5 ? "feliz" : "serio"} pose={golpe > 0 && golpe < 1 ? "saludo" : "firme"} />
    </g>
    {/* ficha que vuela y falla */}
    {t > tDom - 0.2 && (() => { const k = ramp(t, tDom - 0.2, tDom + 0.9); return <g transform={`translate(${lerp(420, 1000, k)} ${lerp(1050, 600, k) + 400 * k * k}) rotate(${k * 900})`}>
      <rect x={-30} y={-60} width={60} height={120} rx={10} fill="#fffaf0" {...ink} /><path d="M-30 0 L30 0" {...ink} /><circle cx={0} cy={-30} r={7} fill={TINTA} /><circle cx={0} cy={30} r={7} fill={TINTA} /></g>; })()}
    <Emu x={830} y={1270} s={1.45} f={-1} ojo={golpe > 0.5 ? "feliz" : "normal"} boca={golpe > 0.5 ? 1 : 0} mira={-1} salto={golpe > 0.5 ? Math.abs(Math.sin(t * 12)) * 30 : 0} />
    <Cartel x={540} y={330} texto="10 BALAS" k={ramp(t, 0.2, 0.6)} c={OCRE} tam={110} />
    <Cartel x={540} y={500} texto="1 PÁJARO" k={ramp(t, 0.9, 1.3)} rot={4} c={CREMAC} tam={90} />
    {golpe > 0.5 && <text x={760} y={900} fontFamily="Fredoka" fontWeight={700} fontSize={70} fill={TINTA} transform={`rotate(-8 760 900)`}>JA JA JA</text>}
  </g>;
};
const S9: React.FC<SceneProps> = ({ t, e }) => {
  const tGan = cuando(e, "ganaron", 2.6); const fiesta = t > tGan;
  return <g>
    <rect width={W} height={H} fill="#f0b46a" /><Sol x={540} y={980} t={t} r={210} c="#f6d27a" />
    <path d="M-100 1120 Q300 860 540 900 Q800 860 1200 1120 L1200 2100 L-100 2100Z" fill="#8a5a3a" {...ink} />
    {[0, 1, 2].map((i) => <Emu key={i} x={330 + i * 210} y={940 + Math.abs(i - 1) * 50} s={1.25} f={i === 0 ? 1 : -1} ojo={fiesta ? "feliz" : "normal"} boca={fiesta ? 1 : 0} salto={fiesta ? Math.abs(Math.sin(t * 9 + i)) * 60 : 0} />)}
    {/* bandera de pluma */}
    <g transform="translate(540 760)"><path d="M0 0 L0 -220" {...ink} strokeWidth={7} /><path d={`M0 -220 Q60 ${-200 + Math.sin(t * 6) * 10} 120 -190 Q60 -170 0 -150Z`} fill={ROJO} {...ink} />
      <path d={`M40 -200 q12 6 4 22`} fill="none" stroke={CREMAC} strokeWidth={5} /></g>
    {/* camión que se va */}
    <g transform={`translate(${lerp(300, -500, ramp(t, 0.3, 3.5))} 0)`}><Camion x={300} y={1700} s={0.6} rueda={-t * 400} /></g>
    <Cartel x={540} y={330} texto="EMÚS 1 · EJÉRCITO 0" k={ramp(t, tGan - 0.2, tGan + 0.2)} c={CREMAC} tam={72} />
    {fiesta && [...Array(24)].map((_, i) => { const k = ((t - tGan) * 0.6 + rnd(i)) % 1; return <rect key={i} x={rnd(i + 5) * 1080} y={k * 1300} width={18} height={30} fill={[OCRE, ROJO, CIELO, OLIVA][i % 4]} transform={`rotate(${t * 300 + i * 40} ${rnd(i + 5) * 1080} ${k * 1300})`} {...ink} strokeWidth={2} />; })}
  </g>;
};
const S10: React.FC<SceneProps> = ({ t }) => (
  <g>
    <rect width={W / 2} height={H} fill={KAKI} /><rect x={W / 2} width={W / 2} height={H} fill="#8fa7b3" />
    <path d={`M540 0 L${540 + Math.sin(t * 4) * 20} 1920`} {...ink} strokeWidth={8} />
    <Soldado x={270} y={1560} s={2.3} cara="serio" pose="saludo" />
    <Emu x={820} y={1560} s={2.2} f={-1} ojo="feliz" mira={-1} />
    <Cartel x={540} y={420} texto="¿DE QUÉ LADO?" k={ramp(t, 0.2, 0.6)} c={OCRE} tam={96} />
    <text x={540} y={1880} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={42} fill={TINTA}>comenta 👇 · @trendversotv</text>
  </g>
);
const ESCENAS: Record<number, React.FC<SceneProps>> = { 1: S1, 2: S2, 3: S3, 4: S4, 5: S5, 6: S6, 7: S7, 8: S8, 9: S9, 10: S10 };
// movimiento de cámara por escena (la cámara nunca se detiene): [zoom inicio, zoom fin, dx, dy]
const CAM: Record<number, [number, number, number, number]> = { 1: [1.0, 1.12, 0, -40], 2: [1.15, 1.0, -60, 0], 3: [1.0, 1.08, 40, 20], 4: [1.12, 1.25, -30, 30], 5: [1.0, 1.1, 0, 40],
  6: [1.05, 1.18, 40, -30], 7: [1.2, 1.0, 0, 0], 8: [1.0, 1.12, 30, 20], 9: [1.18, 1.0, 0, -50], 10: [1.0, 1.06, 0, 0] };

export const Tinta: React.FC<{ plan: Plan }> = ({ plan }) => {
  const [h] = React.useState(() => delayRender("fuentes"));
  React.useEffect(() => {
    const fs = [new FontFace("Fredoka", `url(${staticFile("fonts/Fredoka-700.woff2")})`, { weight: "700" }), new FontFace("Fredoka", `url(${staticFile("fonts/Fredoka-600.woff2")})`, { weight: "600" })];
    Promise.all(fs.map((x) => x.load())).then((ls) => { ls.forEach((x) => (document as any).fonts.add(x)); continueRender(h); }).catch(() => continueRender(h));
  }, [h]);
  const f = useCurrentFrame(); const t = f / 30; FRAME = f;
  const i = Math.max(0, plan.escenas.findIndex((e) => t >= e.a && t < e.b)); const e = plan.escenas[i];
  const lt = t - e.a, dur = e.b - e.a;
  const Esc = ESCENAS[e.id];
  // látigo: 5 cuadros alrededor de cada corte
  const aCorte = Math.min(t - e.a, e.b - t); const latigo = i > 0 && t - e.a < 3 / 30 ? 1 - (t - e.a) / (3 / 30) : (e.b - t < 2.5 / 30 && i < plan.escenas.length - 1 ? 1 - (e.b - t) / (2.5 / 30) : 0);
  const lado = t - e.a < 3 / 30 ? -1 : 1;
  const [z0, z1, dx, dy] = CAM[e.id] ?? [1, 1.08, 0, 0]; const k = lt / dur;
  let z = lerp(z0, z1, k), cx = dx * k, cy = dy * k;
  for (const g of plan.golpes) { const q = t - g; if (q >= 0 && q < 0.3) { const a = (1 - q / 0.3) * 16; cx += Math.sin(q * 95) * a; cy += Math.cos(q * 80) * a; z += (1 - q / 0.3) * 0.04; } }
  const gx = (rnd(Math.floor(f / 2)) - 0.5) * 3, gy = (rnd(Math.floor(f / 2) + 7) - 0.5) * 3; // vaivén de proyector
  const hierve = Math.floor(f / 2) % 3; // tinta que hierve: 3 variantes, cambia cada 2 cuadros
  const sub = plan.subs.find((s) => t >= s.t0 && t < s.t1);
  const parpadeo = 0.94 + rnd(f) * 0.06;
  return (
    <AbsoluteFill style={{ background: PAPEL }}>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
        <defs>
          {[0, 1, 2].map((s) => <filter key={s} id={`hierve${s}`} x="-5%" y="-5%" width="110%" height="110%">
            <feTurbulence type="fractalNoise" baseFrequency="0.022" numOctaves={2} seed={s * 17 + 3} result="r" />
            <feDisplacementMap in="SourceGraphic" in2="r" scale={5} xChannelSelector="R" yChannelSelector="G" /></filter>)}
          <filter id="grano"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={1} seed={f % 30} /><feColorMatrix values="0 0 0 0 0.09  0 0 0 0 0.05  0 0 0 0 0.03  0 0 0 0.55 0" /></filter>
          <filter id="papel"><feTurbulence type="fractalNoise" baseFrequency="0.012" numOctaves={4} seed={4} /><feColorMatrix values="0 0 0 0 0.55  0 0 0 0 0.42  0 0 0 0 0.25  0 0 0 0.22 0" /></filter>
          <filter id="latigo"><feGaussianBlur stdDeviation={`${latigo * 40} 0`} /></filter>
          <radialGradient id="vin" cx="50%" cy="50%" r="72%"><stop offset="55%" stopColor="#1a0e06" stopOpacity={0} /><stop offset="100%" stopColor="#1a0e06" stopOpacity={0.6} /></radialGradient>
        </defs>
        <g filter={latigo > 0 ? "url(#latigo)" : undefined} transform={`translate(${lado * latigo * 260} 0)`}>
          <g transform={`translate(${540 + gx} ${960 + gy}) scale(${z}) translate(${-540 + cx} ${-960 + cy})`}>
            <g filter={`url(#hierve${hierve})`}><Esc t={lt} e={e} f={f} /></g>
          </g>
        </g>
        {latigo > 0 && [...Array(14)].map((_, j) => <rect key={j} x={-200 + rnd(j + f) * 1300} y={rnd(j * 3) * 1920} width={300 + rnd(j) * 500} height={6} fill={TINTA} opacity={0.35 * latigo} />)}
        {/* acabado de película vieja */}
        <rect width={W} height={H} filter="url(#papel)" />
        <rect width={W} height={H} filter="url(#grano)" opacity={0.5} />
        {rnd(f * 3) > 0.82 && <path d={`M${rnd(f) * 1080} 0 L${rnd(f) * 1080 + 10} 1920`} stroke="#2a1a10" strokeWidth={1.5} opacity={0.35} />}
        {[...Array(4)].map((_, j) => rnd(f + j * 11) > 0.7 ? <circle key={j} cx={rnd(f * 7 + j) * 1080} cy={rnd(f * 5 + j) * 1920} r={2 + rnd(j + f) * 4} fill="#2a1a10" opacity={0.5} /> : null)}
        <rect width={W} height={H} fill="url(#vin)" />
        <rect width={W} height={H} fill="#000" opacity={1 - parpadeo} />
        {/* subtítulo amarillo de 1-3 palabras */}
        {sub && (() => { const kk = back(Math.min(1, (t - sub.t0) / 0.12)); const txt = sub.txt.toUpperCase();
          const fs = Math.min(112, 1500 / Math.max(1, txt.length));
          return <g transform={`translate(540 1775) scale(${kk}) rotate(${(rnd(sub.t0 * 10) - 0.5) * 5})`}>
            <text x={0} y={0} textAnchor="middle" fontFamily="Fredoka" fontWeight={700} fontSize={fs} fill="#ffd23f" stroke={TINTA} strokeWidth={22} strokeLinejoin="round" paintOrder="stroke">{txt}</text></g>; })()}
      </svg>
      <Audio src={staticFile(plan.audio)} />
    </AbsoluteFill>
  );
};
