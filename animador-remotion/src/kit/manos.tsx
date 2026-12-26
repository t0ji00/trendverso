// JUEGO DE MANOS DE TRENDVERSO (estilo C, aprobado por el autor el 22 dic 2026).
// Manos ya dibujadas, con anatomía correcta. NO dibujar manos nuevas a mano: usar <Mano> (HTML) o <ManoSvg> (dentro de un <svg>).
// Guía de uso y poses: marca/personajes/manos/LEEME.md
import React from "react";
import { Img, staticFile, delayRender, continueRender } from "remotion";

export const DATOS = {"abierta": {"muneca": [450.0, 810.0], "ang": 102.16, "proy": 0.999, "esc": 780.0, "cuadros": 8},
  "billetes": {"muneca": [465.0, 937.5], "ang": 118.03, "proy": 1.0, "esc": 705.0, "objeto": {"x": 637.3, "y": 398.82, "w": 253.8, "h": 560.46, "rot": 7.89},
  "cuadros": 0},
  "escribir": {"muneca": [405.0, 780.0], "ang": 126.06, "proy": 0.975, "esc": 750.0, "objeto": {"x": 789.0, "y": 598.48, "w": 25.5, "h": 532.82, "rot": -21.91},
  "cuadros": 0},
  "explicar": {"muneca": [360.0, 645.0], "ang": 163.68, "proy": 0.534, "esc": 810.0, "cuadros": 8},
  "movil": {"muneca": [367.5, 810.0], "ang": 149.91, "proy": 0.999, "esc": 750.0, "objeto": {"x": 557.38, "y": 612.0, "w": 315.0, "h": 644.02, "rot": 2.07},
  "cuadros": 0},
  "pinza": {"muneca": [517.5, 750.0], "ang": 103.4, "proy": 0.999, "esc": 780.0, "objeto": {"x": 282.64, "y": 352.84, "w": 144.3, "h": 140.91, "rot": 18.25},
  "cuadros": 0},
  "pulgar": {"muneca": [405.0, 600.0], "ang": 178.08, "proy": 1.0, "esc": 780.0, "cuadros": 8},
  "puno": {"muneca": [480.0, 705.0], "ang": 88.21, "proy": 1.0, "esc": 810.0, "cuadros": 8},
  "reposo": {"muneca": [495.0, 435.0], "ang": -86.78, "proy": 0.998, "esc": 660.0, "cuadros": 0},
  "saludo": {"muneca": [450.0, 810.0], "ang": 95.58, "proy": 1.0, "esc": 780.0, "cuadros": 8},
  "senalar": {"muneca": [510.0, 765.0], "ang": 81.98, "proy": 1.0, "esc": 780.0, "cuadros": 8},
  "taza": {"muneca": [577.5, 570.0], "ang": -6.23, "proy": 0.998, "esc": 750.0, "objeto": {"x": 290.22, "y": 524.84, "w": 247.5, "h": 347.83, "rot": -1.61},
  "cuadros": 0},
  "teclear": {"muneca": [465.0, 780.0], "ang": 82.66, "proy": 0.76, "esc": 810.0, "cuadros": 8},
  "tocar": {"muneca": [495.0, 780.0], "ang": 75.37, "proy": 0.995, "esc": 780.0, "cuadros": 8}} as const;

export type Pose = keyof typeof DATOS;
type Pt = { x: number; y: number };
const AN = 960;
const AL = 1140;
const rgb = (h: string) => {
  const s = h.replace("#", "");
  const c = s.length === 3 ? s.split("").map((q) => q + q).join("") : s;
  return [0, 2, 4].map((i) => parseInt(c.slice(i, i + 2), 16));
};
// tiñe una capa gris: el tono medio de la capa (185) queda del color pedido
const matriz = (hex: string, base: number) => {
  const [r, g, b] = rgb(hex).map((v) => (v / base).toFixed(4));
  return `${r} 0 0 0 0  0 ${g} 0 0 0  0 0 ${b} 0 0  0 0 0 1 0`;
};
const TONO = { clara: "none", media: "brightness(.84) saturate(1.12)", oscura: "brightness(.56) saturate(1.18)" };
const ss = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

export type PropsMano = {
  pose: Pose;
  x: number; // posición de la MUÑECA en la pantalla
  y: number;
  escala?: number; // 1 = mano de unos 780 px de largo; plano medio ≈ 0.22-0.32, primer plano ≈ 0.6-0.9
  rot?: number; // grados; se ignora si se da `codo`
  codo?: Pt; // punto del codo: la mano se gira sola y el brazo llega hasta ahí
  largoBrazo?: number; // sin `codo`: largo del antebrazo en px de pantalla (0 = sin brazo)
  espejo?: boolean; // cambia de mano (izquierda <-> derecha)
  p?: number; // 0..1: abrir/formar la pose (abierta, saludo, explicar, senalar, pulgar, puno) o ciclo (teclear, tocar)
  manga?: string; // color de la tela (el mismo de la ropa del personaje)
  borde?: string; // color de la luz de borde (la de la escena)
  bordeFuerza?: number; // 0..1
  tono?: keyof typeof TONO; // protagonistas: "clara"
  luz?: number; // brillo general (0.5 noche … 1 normal)
  objeto?: React.ReactNode; // lo que sostiene: ocupa el hueco exacto entre la palma y los dedos
};

let n = 0;
export const Mano: React.FC<PropsMano> = ({
  pose, x, y, escala = 0.5, rot = 0, codo, largoBrazo = 420, espejo = false, p = 1, manga = "#6E7A6E",
  borde = "#FFC98A", bordeFuerza = 0.55, tono = "clara", luz = 1, objeto,
}) => {
  const id = React.useMemo(() => `mano${n++}`, []);
  const d = DATOS[pose] as any;
  const [mx, my] = d.muneca;
  const s = espejo ? -1 : 1;
  // ángulo del antebrazo (de la muñeca al codo) dentro del dibujo, y giro para que mire al codo pedido
  const a = (d.ang * Math.PI) / 180;
  const aP = Math.atan2(Math.sin(a), s * Math.cos(a));
  const giro = codo ? ((Math.atan2(codo.y - y, codo.x - x) - aP) * 180) / Math.PI : rot;
  const largo = codo ? Math.hypot(codo.x - x, codo.y - y) / escala : largoBrazo / escala;
  const N = d.cuadros as number;
  const ciclo = pose === "teclear" || pose === "tocar";
  const i = ciclo ? Math.floor((((p % 1) + 1) % 1) * N) % N : Math.round(Math.min(1, Math.max(0, p)) * (N - 1));
  const suf = N ? `_${i}` : "";
  const src = (capa: string) => staticFile(`manos/${pose}${capa}.webp`);
  const capa: React.CSSProperties = { position: "absolute", left: 0, top: 0, width: AN, height: AL, maxWidth: "none" };
  // brazo dibujado: sigue la manga hasta el codo con la misma luz
  const esc = d.esc as number;
  const r0 = esc * 0.188;
  const r1 = esc * 0.25;
  const ini = esc * d.proy * 0.36;
  const u = [Math.cos(a), Math.sin(a)];
  const q = [-u[1], u[0]];
  const P = (l: number, w: number) => `${(mx + u[0] * l + q[0] * w).toFixed(1)} ${(my + u[1] * l + q[1] * w).toFixed(1)}`;
  const fin = Math.max(ini + 1, largo);
  const tono3 = [-1, -0.8, -0.5, 0, 0.5, 0.8, 1].map((k) => {
    const z = Math.sqrt(Math.max(0, 1 - k * k));
    const t = (q[0] * k * -0.5 + q[1] * k * -0.55 + z * 0.67) / 1.0;
    const g = Math.max(98, (70 + 90 * ss(-0.25, 0.2, t) + 55 * ss(0.1, 0.6, t) + 30 * ss(0.55, 1, t)) * 0.86);
    return { o: (k + 1) / 2, g: Math.round(g) };
  });
  const obj = d.objeto;
  return (
    <div style={{ position: "absolute", left: x - mx, top: y - my, width: AN, height: AL, transformOrigin: `${mx}px ${my}px`, transform: `rotate(${giro.toFixed(3)}deg) scale(${escala * s}, ${escala})`, filter: luz !== 1 ? `brightness(${luz})` : undefined }}>
      <svg width={AN} height={AL} style={{ ...capa, overflow: "visible" }}>
        <defs>
          <filter id={`${id}t`} colorInterpolationFilters="sRGB" x="-10%" y="-10%" width="120%" height="120%">
            <feColorMatrix type="matrix" values={matriz(manga, 185)} />
          </filter>
          <filter id={`${id}b`} colorInterpolationFilters="sRGB">
            <feColorMatrix type="matrix" values={matriz(borde, 255)} />
          </filter>
          <linearGradient id={`${id}g`} gradientUnits="userSpaceOnUse" x1={mx - q[0] * r0} y1={my - q[1] * r0} x2={mx + q[0] * r0} y2={my + q[1] * r0}>
            {tono3.map((c) => (
              <stop key={c.o} offset={c.o} stopColor={`rgb(${c.g},${c.g},${c.g})`} />
            ))}
          </linearGradient>
        </defs>
        {largo > ini && (
          <path
            d={`M${P(ini * 0.76, -r0 * 0.84)} Q${P(ini * 0.92, -r0 * 0.94)} ${P(ini, -r0)} C${P(ini + (fin - ini) * 0.4, -r0 * 1.08)} ${P(ini + (fin - ini) * 0.7, -r1)} ${P(fin, -r1)} C${P(fin + r1 * 1.15, -r1)} ${P(fin + r1 * 1.15, r1)} ${P(fin, r1)} C${P(ini + (fin - ini) * 0.7, r1)} ${P(ini + (fin - ini) * 0.4, r0 * 1.08)} ${P(ini, r0)} Q${P(ini * 0.92, r0 * 0.94)} ${P(ini * 0.76, r0 * 0.84)} Z`}
            fill={`url(#${id}g)`}
            filter={`url(#${id}t)`}
          />
        )}
      </svg>
      <Img src={src(`${suf}_mano`)} style={{ ...capa, filter: TONO[tono] }} />
      <Img src={src("_manga")} style={{ ...capa, filter: `url(#${id}t)` }} />
      {obj && objeto !== null && (
        <div style={{ position: "absolute", left: obj.x - obj.w / 2, top: obj.y - obj.h / 2, width: obj.w, height: obj.h, transform: `rotate(${obj.rot}deg) scaleX(${s})` }}>
          {objeto ?? <ObjetoDe pose={pose} w={obj.w} h={obj.h} />}
        </div>
      )}
      {obj && <Img src={src("_frente")} style={{ ...capa, filter: TONO[tono] }} />}
      {bordeFuerza > 0 && <Img src={src(`${suf}_borde`)} style={{ ...capa, opacity: bordeFuerza, filter: `url(#${id}b)` }} />}
    </div>
  );
};

// La misma mano dentro de un <svg> (coordenadas del svg)
export const ManoSvg: React.FC<PropsMano> = (props) => (
  <foreignObject x={0} y={0} width={1} height={1} style={{ overflow: "visible" }}>
    <div style={{ position: "relative", width: 1, height: 1 }}>
      <Mano {...props} />
    </div>
  </foreignObject>
);

// ── Objetos listos (llenan el hueco de su pose) ─────────────────────────────
export const Celular: React.FC<{ children?: React.ReactNode; fondo?: string }> = ({ children, fondo = "linear-gradient(170deg,#22384A,#111B26)" }) => (
  <div style={{ position: "absolute", inset: 0, borderRadius: "12% / 6%", background: "#0B0E13", boxShadow: "inset 0 0 0 3px #2C343E, -6px 10px 26px rgba(0,0,0,.45)" }}>
    <div style={{ position: "absolute", inset: "2.2% 4%", borderRadius: "9% / 4.5%", overflow: "hidden", background: fondo }}>{children}</div>
  </div>
);
export const Moneda: React.FC = () => (
  <svg viewBox="0 0 100 100" width="100%" height="100%" style={{ position: "absolute", overflow: "visible" }}>
    <circle cx={51.5} cy={52.5} r={49} fill="#6B4714" />
    <circle cx={50} cy={50} r={49} fill="#C8922E" />
    <circle cx={50} cy={50} r={42} fill="#DDAE4B" />
    <circle cx={50} cy={50} r={41} fill="none" stroke="#9A6B1E" strokeWidth={2.2} />
    <circle cx={50} cy={50} r={26} fill="none" stroke="#B98326" strokeWidth={3} />
    <path d="M12 44 A39 39 0 0 1 44 12" stroke="#FBE6AE" strokeWidth={4} fill="none" strokeLinecap="round" opacity={0.85} />
  </svg>
);
export const Taza: React.FC<{ color?: string }> = ({ color = "#B65A3C" }) => (
  <svg viewBox="0 0 100 140" preserveAspectRatio="none" width="100%" height="100%" style={{ position: "absolute", overflow: "visible" }}>
    <defs>
      <linearGradient id="tazaL" x1="0" x2="1">
        <stop offset="0" stopColor="#fff" stopOpacity={0.05} />
        <stop offset="0.25" stopColor="#fff" stopOpacity={0.32} />
        <stop offset="0.6" stopColor="#000" stopOpacity={0.08} />
        <stop offset="1" stopColor="#000" stopOpacity={0.5} />
      </linearGradient>
    </defs>
    <path d="M0 0 L0 134 C0 141 12 145 50 145 C88 145 100 141 100 134 L100 0 Z" fill={color} />
    <path d="M0 0 L0 134 C0 141 12 145 50 145 C88 145 100 141 100 134 L100 0 Z" fill="url(#tazaL)" />
    <ellipse cx={50} cy={0} rx={50} ry={9} fill={color} />
    <ellipse cx={50} cy={0} rx={50} ry={9} fill="#fff" opacity={0.22} />
    <ellipse cx={50} cy={0.6} rx={45} ry={7.2} fill="#2A160D" />
    <ellipse cx={50} cy={2.4} rx={41} ry={5} fill="#5A3420" />
  </svg>
);
export const Billetes: React.FC<{ cantidad?: number; color?: string }> = ({ cantidad = 4, color = "#8FA383" }) => (
  <>
    {Array.from({ length: cantidad }).map((_, i) => {
      const k = cantidad - 1 - i;
      return (
        <div key={i} style={{ position: "absolute", inset: 0, transformOrigin: "50% 88%", transform: `rotate(${(k - (cantidad - 1) / 2) * 7}deg)`, background: color, filter: `brightness(${1 - k * 0.07})`, boxShadow: "0 3px 10px rgba(0,0,0,.4)", borderRadius: 4 }}>
          <svg viewBox="0 0 100 230" preserveAspectRatio="none" width="100%" height="100%">
            <rect x={6} y={6} width={88} height={218} fill="none" stroke="#4F6349" strokeWidth={2} />
            <rect x={11} y={11} width={78} height={208} fill="none" stroke="#6D8163" strokeWidth={1} />
            <ellipse cx={50} cy={115} rx={26} ry={36} fill="#A9BA9C" stroke="#4F6349" strokeWidth={2} />
            <ellipse cx={50} cy={115} rx={18} ry={27} fill="none" stroke="#6D8163" strokeWidth={1.4} />
            <circle cx={24} cy={28} r={8} fill="none" stroke="#4F6349" strokeWidth={2} />
            <circle cx={76} cy={202} r={8} fill="none" stroke="#4F6349" strokeWidth={2} />
          </svg>
        </div>
      );
    })}
  </>
);
export const Lapiz: React.FC<{ color?: string }> = ({ color = "#C98A2B" }) => (
  <svg viewBox="0 0 26 533" preserveAspectRatio="none" width="100%" height="100%" style={{ position: "absolute", overflow: "visible" }}>
    <rect x={1} y={0} width={24} height={22} rx={6} fill="#B5655A" />
    <rect x={1} y={20} width={24} height={16} fill="#A9ADB0" />
    <rect x={1} y={36} width={24} height={450} fill={color} />
    <rect x={1} y={36} width={7} height={450} fill="#fff" opacity={0.3} />
    <rect x={18} y={36} width={7} height={450} fill="#000" opacity={0.28} />
    <path d="M1 486 L25 486 L16 522 L10 522 Z" fill="#E3C49A" />
    <path d="M10 521 L16 521 L13 533 Z" fill="#26221F" />
  </svg>
);
const ObjetoDe: React.FC<{ pose: Pose; w: number; h: number }> = ({ pose }) => {
  if (pose === "movil") return <Celular />;
  if (pose === "pinza") return <Moneda />;
  if (pose === "taza") return <Taza />;
  if (pose === "billetes") return <Billetes />;
  if (pose === "escribir") return <Lapiz />;
  return null;
};

// Llamar una vez al principio (fuera del componente) con las poses del video: evita parpadeos al cambiar de cuadro.
export const precargarManos = (poses: Pose[]) => {
  if (typeof window === "undefined") return;
  const h = delayRender("manos");
  const urls = poses.flatMap((k) => {
    const N = (DATOS[k] as any).cuadros as number;
    const fijo = [`${k}_manga`, ...((DATOS[k] as any).objeto ? [`${k}_frente`] : [])];
    const mov = N ? Array.from({ length: N }).flatMap((_, i) => [`${k}_${i}_mano`, `${k}_${i}_borde`]) : [`${k}_mano`, `${k}_borde`];
    return [...fijo, ...mov];
  });
  Promise.all(urls.map((u) => new Promise<void>((ok) => { const im = new Image(); im.onload = im.onerror = () => ok(); im.src = staticFile(`manos/${u}.webp`); }))).then(() => continueRender(h));
};
