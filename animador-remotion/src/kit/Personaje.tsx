// Personaje del kit Trendverso, estilo «plano moderno».
// Todo se calcula a partir del tiempo absoluto `t` (segundos), así es determinista en cada cuadro.
// Coordenadas locales: (0,0) = entre los pies; el personaje mide ~780 px a escala 1.
import React from "react";
import { PIEL, PELO, tono, rnd } from "./estilo";

export type Pose =
  | "reposo" | "presenta" | "senala" | "senala_arriba" | "saluda" | "brazos_arriba" | "explica"
  | "pensando" | "encoge" | "sorpresa" | "cruzados" | "celebra" | "manos_cadera"
  | "mano_pecho" | "pulgar_arriba" | "facepalm" | "risa" | "sostiene";
export type Animo = "feliz" | "neutral" | "sorpresa" | "serio" | "enojado" | "triste" | "picaro";
export type Peinado = "rizos" | "corto" | "largo" | "coleta" | "calvo" | "afro" | "peinado_atras" | "mono" | "melena";

export interface Look {
  piel?: keyof typeof PIEL | string;
  pelo?: Peinado;
  colorPelo?: keyof typeof PELO | string;
  barba?: "no" | "barba" | "bigote" | "candado" | "ligera";
  lentes?: "no" | "normales" | "sol" | "gruesos";
  boina?: string | null;               // gorra plana (estilo boina/flat cap)
  ropa?: "camiseta" | "chaqueta" | "traje" | "sudadera" | "vestido" | "bata";
  colorRopa?: string;
  colorInterior?: string; // camisa bajo chaqueta / corbata
  colorPantalon?: string;
  colorZapatos?: string;
  pin?: boolean; // pin de planeta Trendverso
  gorra?: string | null;
  altura?: number; // 0.85-1.15
  complexion?: number; // 0.85-1.25 ancho
  semilla?: number;
}

export interface PersonajeProps extends Look {
  t: number; // tiempo absoluto (s)
  x: number;
  y: number; // posición de los pies
  escala?: number;
  mira?: 1 | -1; // 1 = hacia la derecha del espectador
  poses?: { t: number; pose: Pose }[];
  animo?: Animo;
  animos?: { t: number; animo: Animo }[];
  habla?: ([number, number] | [number, number, string])[]; // intervalos en los que habla (+ palabra, para las sílabas)
  sostiene?: "claqueta" | "telefono" | "tarjeta" | "microfono" | null; // objeto en la mano derecha
  textoObjeto?: string;
  estampado?: boolean;   // estampado TRENDVERSO en la camiseta
  cadena?: boolean;
  reacciones?: { t: number; tipo: "!" | "?" | "corazon" | "risa" | "fuego" | "idea" }[];
  sombra?: boolean;
  luz?: -1 | 0 | 1; // de dónde viene la luz dura (pantalla): -1 izquierda, 1 derecha, 0 sin sombras duras
  caminando?: boolean; // balanceo de piernas y brazos al caminar
  giro?: number; // -1..1: cuánto se gira hacia su frente (3/4). Por defecto 0.3
  contorno?: number; // grosor del contorno (estilo cartoon de TV); 0 = plano moderno sin contorno
  ojosGrandes?: boolean;
  cabeza?: number;                    // tamaño de la cabeza (1 = normal)
  cara?: "redonda" | "angular";      // angular = mandíbula marcada, pómulos y mentón
  fisico?: "normal" | "atletico";     // atletico = hombros anchos, cintura estrecha (forma de V)
  tatuajeCara?: "cruz" | null;        // cruz pequeña bajo el ojo
  tatuajesBrazos?: boolean;           // tatuajes en los antebrazos (con manga corta)
  tenis?: "altos" | "bajos" | null;   // tenis de bota alta estilo básquet (sin logos de marca)
  colorTenis?: [string, string, string]; // [base, panel, suela]
}

const ANG: Record<Pose, { L: [number, number]; R: [number, number]; dedoR?: boolean; dedoL?: boolean; manoAbiertaR?: boolean; pulgarR?: boolean }> = {
  // [ángulo brazo (0 abajo, 90 horizontal hacia afuera, 180 arriba), flexión del codo]
  reposo: { L: [10, 8], R: [10, 8] },
  presenta: { L: [12, 10], R: [78, -8], manoAbiertaR: true },
  senala: { L: [14, 10], R: [105, -12], dedoR: true },
  senala_arriba: { L: [14, 10], R: [155, 0], dedoR: true },
  saluda: { L: [12, 8], R: [148, 14], manoAbiertaR: true },
  brazos_arriba: { L: [163, 0], R: [163, 0] },
  explica: { L: [38, 70], R: [44, 64] },
  pensando: { L: [18, 95], R: [24, 150] },
  encoge: { L: [62, -95], R: [62, -95] },
  sorpresa: { L: [55, 125], R: [55, 125] },
  cruzados: { L: [22, 128], R: [22, 128] },
  celebra: { L: [148, 2], R: [148, 2] },
  manos_cadera: { L: [40, -110], R: [40, -110] },
  mano_pecho: { L: [12, 10], R: [18, 135] },
  pulgar_arriba: { L: [12, 10], R: [70, 85], pulgarR: true },
  facepalm: { L: [12, 10], R: [28, 162] },
  risa: { L: [30, 120], R: [30, 120] },
  sostiene: { L: [12, 10], R: [48, 70] },
};

const ease = (x: number) => {
  const c1 = 1.70158, c3 = c1 + 1;
  const k = Math.min(1, Math.max(0, x));
  return 1 + c3 * Math.pow(k - 1, 3) + c1 * Math.pow(k - 1, 2);
};

function poseEn(poses: { t: number; pose: Pose }[], t: number) {
  const ps = poses.length ? poses : [{ t: 0, pose: "reposo" as Pose }];
  let i = 0;
  for (let k = 0; k < ps.length; k++) if (ps[k].t <= t) i = k;
  const cur = ANG[ps[i].pose];
  const prev = ANG[ps[Math.max(0, i - 1)].pose];
  const k = i === 0 ? 1 : ease((t - ps[i].t) / 0.38);
  const lerp = (a: [number, number], b: [number, number]): [number, number] => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
  return { L: lerp(prev.L, cur.L), R: lerp(prev.R, cur.R), info: k > 0.5 ? cur : prev, nombre: ps[i].pose, desde: ps[i].t };
}

function animoEn(p: PersonajeProps, t: number): Animo {
  if (p.animos && p.animos.length) {
    let a = p.animos[0].animo;
    for (const x of p.animos) if (x.t <= t) a = x.animo;
    return a;
  }
  return p.animo || "feliz";
}

// Visema según la letra que suena en ese instante: A (abierta), E/I (ancha), O/U (redonda), M (cerrada), F (dientes)
function boca(p: PersonajeProps, t: number): { ab: number; v: "A" | "E" | "O" | "M" | "F" | "-" } {
  for (const it of p.habla || []) {
    const [a, b, w] = it as [number, number, string?];
    if (t >= a && t <= b) {
      const letras = (w || "").toLowerCase().normalize("NFD").replace(/[^a-zñ]/g, "") || "a";
      const k = Math.min(letras.length - 1, Math.floor(((t - a) / Math.max(0.05, b - a)) * letras.length));
      const c = letras[k];
      const v = "a".includes(c) ? "A" : "ei".includes(c) ? "E" : "ou".includes(c) ? "O" : "mbp".includes(c) ? "M" : "fv".includes(c) ? "F" : "-";
      const ph = (t - a) * 13;
      const ab = v === "M" ? 0.08 : v === "A" ? 0.85 + 0.15 * Math.abs(Math.sin(ph)) : v === "O" ? 0.6 : v === "E" ? 0.45 : v === "F" ? 0.25 : 0.4 + 0.3 * Math.abs(Math.sin(ph));
      return { ab, v };
    }
  }
  return { ab: 0, v: "-" };
}

const TINTA = "#1d1220";

// Objeto sostenido en la mano (coordenadas de la mano)
export const Objeto3: React.FC<{ tipo: "claqueta" | "telefono" | "tarjeta" | "microfono"; texto?: string }> = ({ tipo, texto }) => {
  if (tipo === "telefono") return <g transform="translate(-10 20) rotate(-90)"><rect x={-30} y={-56} width={60} height={112} rx={12} fill="#1f2937" /><rect x={-24} y={-46} width={48} height={88} rx={6} fill="#60a5fa" /></g>;
  if (tipo === "microfono") return <g transform="translate(0 10) rotate(180)"><rect x={-9} y={0} width={18} height={80} rx={6} fill="#374151" /><circle cx={0} cy={-6} r={24} fill="#9ca3af" /></g>;
  if (tipo === "claqueta") return <g transform="translate(-20 30) rotate(-90) scale(0.55)"><rect x={-90} y={-30} width={180} height={110} rx={10} fill="#1f2937" /><rect x={-90} y={-70} width={180} height={36} rx={6} fill="#111827" />{[0, 1, 2, 3].map((i) => <path key={i} d={`M${-80 + i * 45} -70 l22 0 l-16 36 l-22 0z`} fill="#fff" />)}</g>;
  return (
    <g transform="translate(-20 30) rotate(-90)">
      <rect x={-90} y={-60} width={180} height={120} rx={14} fill="#fff7d6" />
      <text x={0} y={8} textAnchor="middle" dominantBaseline="middle" fontFamily="Poppins" fontWeight="700" fontSize={texto && texto.length > 8 ? 26 : 40} fill="#1d1220">{(texto || "DATO").slice(0, 14)}</text>
    </g>
  );
};

// Mano en coordenadas locales: muñeca en (0,0), dedos hacia +y; el pulgar hacia -x.
export const Mano: React.FC<{ tipo: "relajada" | "abierta" | "puno" | "dedo" | "pulgar"; piel: string; sombra: string }> = ({ tipo, piel, sombra }) => {
  if (tipo === "pulgar") return (
    <g>
      <rect x={-22} y={2} width={44} height={40} rx={16} fill={piel} />
      <path d="M-14 30 L14 30 M-14 20 L14 20" stroke={sombra} strokeWidth={4} />
      <rect x={-36} y={-30} width={15} height={40} rx={7.5} fill={piel} />
    </g>
  );
  if (tipo === "abierta") return (
    <g>
      <path d="M-24 4 Q-28 34 -18 44 L18 44 Q28 34 24 4z" fill={piel} />
      {[-16, -5, 6, 17].map((x, i) => <rect key={x} x={x - 6} y={34} width={12} height={[26, 32, 30, 22][i]} rx={6} fill={piel} transform={`rotate(${(x) * 0.6} ${x} 34)`} />)}
      <rect x={-40} y={6} width={12} height={28} rx={6} fill={piel} transform="rotate(48 -34 20)" />
      <path d="M-14 22 Q0 30 14 22" stroke={sombra} strokeWidth={4} fill="none" />
    </g>
  );
  if (tipo === "dedo") return (
    <g>
      <rect x={-22} y={2} width={44} height={40} rx={16} fill={piel} />
      <rect x={-4} y={30} width={14} height={44} rx={7} fill={piel} />
      <path d="M-18 30 L-6 30 M-18 20 L-6 20" stroke={sombra} strokeWidth={4} />
      <rect x={-34} y={8} width={14} height={24} rx={7} fill={piel} transform="rotate(30 -27 20)" />
    </g>
  );
  if (tipo === "puno") return (
    <g>
      <rect x={-24} y={2} width={48} height={42} rx={18} fill={piel} />
      <path d="M-14 40 L-14 28 M0 42 L0 28 M14 40 L14 28" stroke={sombra} strokeWidth={4} strokeLinecap="round" />
      <path d="M-24 18 Q-10 26 4 22" stroke={sombra} strokeWidth={5} fill="none" strokeLinecap="round" />
    </g>
  );
  return (
    <g>
      <path d="M-22 2 Q-26 30 -14 46 Q0 54 14 46 Q26 30 22 2z" fill={piel} />
      <path d="M-8 44 L-8 32 M6 46 L6 32" stroke={sombra} strokeWidth={4} strokeLinecap="round" />
      <rect x={-34} y={4} width={13} height={26} rx={6.5} fill={piel} transform="rotate(25 -27 17)" />
    </g>
  );
};

export const Personaje: React.FC<PersonajeProps> = (p) => {
  const t = p.t;
  const piel = (PIEL as any)[p.piel || "morena"] || p.piel || PIEL.morena;
  const pielS = tono(piel, 0.8);
  const pelo = (PELO as any)[p.colorPelo || "negro"] || p.colorPelo || PELO.negro;
  const ropa = p.colorRopa || "#17151c";
  const ropaS = tono(ropa, ropa === "#17151c" ? 0.55 : 0.78);
  const pant = p.colorPantalon || "#2b2d42";
  const zap = p.colorZapatos || "#1f1f1f";
  const alto = p.altura || 1;
  const ancho = p.complexion || 1;
  const sem = p.semilla || 7;
  const R = rnd(sem);

  const { L, R: Rr, info, nombre, desde } = poseEn(p.poses || [], t);
  const an = animoEn(p, t);
  const { ab, v: visema } = boca(p, t);
  const hablando = ab > 0;

  // vida: respiración, rebote al hablar, inclinación de cabeza, parpadeo
  const resp = Math.sin(t * 2.2 + sem) * 0.012;
  const riendo = (p.poses || []).length && poseEn(p.poses || [], t).nombre === "risa";
  const rebote = riendo ? -Math.abs(Math.sin(t * 14)) * 12 : hablando ? -Math.abs(Math.sin(t * 6.5)) * 6 : 0;
  const tilt = (hablando ? Math.sin(t * 2.7 + sem) * 4 : Math.sin(t * 0.9 + sem) * 1.5) + (an === "picaro" ? 6 : an === "triste" ? -4 : 0);
  const cicloP = 2.6 + (sem % 5) * 0.35;
  const fase = (t + sem * 0.37) % cicloP;
  const parpadeo = fase < 0.12 ? Math.abs(Math.sin((fase / 0.12) * Math.PI)) : 0;
  const ojoRy = 18 * (1 - 0.9 * parpadeo) * (an === "sorpresa" ? 1.25 : an === "enojado" ? 0.8 : 1);
  // saludo: la mano oscila
  const wave = nombre === "saluda" ? Math.sin((t - desde) * 9) * 10 : nombre === "explica" ? Math.sin(t * 4) * 10 : nombre === "celebra" ? Math.sin(t * 8) * 8 : 0;

  // ——— geometría ———
  const hombroY = -470 * alto;
  const caderaY = -250 * alto;
  const cabezaY = -622 * alto;
  const g = Math.max(-0.8, Math.min(0.8, p.giro ?? 0.3));
  const hx = (p.fisico === "atletico" ? 112 : 90) * ancho;
  const caraPath = `M0 ${cabezaY - 150} Q96 ${cabezaY - 150} 102 ${cabezaY - 40} Q106 ${cabezaY + 10} 98 ${cabezaY + 56} Q90 ${cabezaY + 96} 52 ${cabezaY + 136} Q28 ${cabezaY + 156} 0 ${cabezaY + 158} Q-28 ${cabezaY + 156} -52 ${cabezaY + 136} Q-90 ${cabezaY + 96} -98 ${cabezaY + 56} Q-106 ${cabezaY + 10} -102 ${cabezaY - 40} Q-96 ${cabezaY - 150} 0 ${cabezaY - 150}z`;
  const oreja = p.cara === "angular" ? 100 : 118;
  const luzL = (p.luz ?? 0) * (p.mira === -1 ? -1 : 1); // luz en coordenadas del personaje

  const brazo = (lado: -1 | 1, a: [number, number], extra = 0) => {
    const [a1d0, a2d] = a;
    const a1d = a1d0 + (p.caminando ? Math.sin(t * 7 + (lado > 0 ? 0 : Math.PI)) * 18 : 0);
    const a1 = ((a1d + extra * 0.3) * Math.PI) / 180;
    const a2 = ((a1d + a2d + extra) * Math.PI) / 180;
    const lejos = Math.sign(g) === lado;            // el brazo del lado hacia donde mira queda detrás
    const sube = Math.max(0, (a1d - 90) / 90);          // brazo arriba: el hombro sube y se abre un poco
    const sx = lado * hx * (lejos ? 1 - 0.35 * Math.abs(g) : 1 - 0.05 * Math.abs(g)) * (1 + 0.08 * sube), sy = hombroY + 34 - 24 * sube;
    const ex = sx + lado * Math.sin(a1) * 125, ey = sy + Math.cos(a1) * 125;
    const wx = ex + lado * Math.sin(a2) * 112, wy = ey + Math.cos(a2) * 112;
    const manga = p.ropa === "camiseta" ? "corta" : "larga";
    const dedo = lado === 1 ? info.dedoR : info.dedoL;
    const abierta = lado === 1 && info.manoAbiertaR;
    const ang = (Math.atan2(wy - ey, wx - ex) * 180) / Math.PI;
    const C = p.contorno || 0;
    return (
      <g key={lado}>
        {C > 0 && <path d={`M${sx} ${sy} L${ex} ${ey} L${wx} ${wy}`} stroke={TINTA} strokeWidth={50 * ancho + 2 * C} strokeLinecap="round" strokeLinejoin="round" fill="none" />}
        {manga === "corta" ? (
          <g>
            <path d={`M${sx} ${sy} L${ex} ${ey}`} stroke={lado === 1 ? pielS : piel} strokeWidth={48 * ancho} strokeLinecap="round" />
            <path d={`M${sx} ${sy} L${sx + (ex - sx) * 0.5} ${sy + (ey - sy) * 0.5}`} stroke={lado === 1 ? ropaS : ropa} strokeWidth={60 * ancho} strokeLinecap="round" />
          </g>
        ) : <path d={`M${sx} ${sy} L${ex} ${ey}`} stroke={lado === 1 ? ropaS : ropa} strokeWidth={50 * ancho} strokeLinecap="round" />}
        <circle cx={sx} cy={sy} r={30 * ancho} fill={lado === 1 ? ropaS : ropa} stroke="none" />
        <path d={`M${ex} ${ey} L${wx} ${wy}`} stroke={manga === "corta" ? piel : lado === 1 ? ropaS : ropa} strokeWidth={44 * ancho} strokeLinecap="round" />
        {manga === "corta" && p.tatuajesBrazos && (() => {
          const ang2 = Math.atan2(wy - ey, wx - ex) * 180 / Math.PI;
          const L = Math.hypot(wx - ex, wy - ey);
          return (
            <g transform={`translate(${ex} ${ey}) rotate(${ang2})`} stroke="none" fill="#1d2a3a" opacity={0.8}>
              <circle cx={L * 0.3} cy={-4} r={9} fill="none" stroke="#1d2a3a" strokeWidth={4} />
              <path d={`M${L * 0.3 - 4} -4 q4 -6 8 0 q-4 6 -8 0z`} />
              <path d={`M${L * 0.48} -14 l10 10 l-10 10 l-10 -10z`} fill="none" stroke="#1d2a3a" strokeWidth={3.5} />
              <rect x={L * 0.62} y={-16} width={5} height={20} rx={2} /><rect x={L * 0.62 - 6} y={-10} width={17} height={5} rx={2} />
              <path d={`M${L * 0.12} 10 q12 -8 24 0 q12 8 24 0`} fill="none" stroke="#1d2a3a" strokeWidth={3.5} />
              <path d={`M${L * 0.74} 8 q8 -10 16 0`} fill="none" stroke="#1d2a3a" strokeWidth={3.5} />
              <path d={`M${-L * 0.35} -12 q10 10 0 22 M${-L * 0.25} -14 l0 26`} fill="none" stroke="#1d2a3a" strokeWidth={3.5} />
            </g>
          );
        })()}

        <g transform={`translate(${wx} ${wy}) rotate(${ang - 90}) scale(${lado === 1 ? 1 : -1} 1)`}>
          <Mano tipo={dedo ? "dedo" : lado === 1 && info.pulgarR ? "pulgar" : abierta ? "abierta" : nombre === "cruzados" || nombre === "celebra" ? "puno" : nombre === "facepalm" && lado === 1 ? "abierta" : "relajada"} piel={piel} sombra={pielS} />
          {lado === 1 && p.sostiene && <Objeto3 tipo={p.sostiene} texto={p.textoObjeto} />}
        </g>
      </g>
    );
  };

  // ——— pelo ———
  const peloAtras = () => {
    if (p.pelo === "largo") return <path d={`M${-135} ${cabezaY - 20} Q${-150} ${cabezaY + 170} ${-110} ${cabezaY + 210} L${110} ${cabezaY + 210} Q${150} ${cabezaY + 170} ${135} ${cabezaY - 20}z`} fill={tono(pelo, 0.85)} />;
    if (p.pelo === "melena") return <path d={`M-140 ${cabezaY - 40} Q-162 ${cabezaY + 90} -150 ${cabezaY + 168} Q-120 ${cabezaY + 186} -86 ${cabezaY + 172} L86 ${cabezaY + 172} Q120 ${cabezaY + 186} 150 ${cabezaY + 168} Q162 ${cabezaY + 90} 140 ${cabezaY - 40}z`} fill={tono(pelo, 0.82)} stroke="#1d1220" strokeWidth={p.contorno ? p.contorno * 0.8 : 0} />;
    if (p.pelo === "afro") return <circle cx={0} cy={cabezaY - 40} r={190} fill={pelo} />;
    if (p.pelo === "coleta") return <circle cx={-60} cy={cabezaY - 135} r={58} fill={pelo} />;
    return null;
  };
  const peloFrente = () => {
    const tipo = p.pelo || "rizos";
    if (tipo === "calvo") return <path d={`M-122 ${cabezaY - 5} Q-128 ${cabezaY - 60} -100 ${cabezaY - 70} L-96 ${cabezaY + 5}z M122 ${cabezaY - 5} Q128 ${cabezaY - 60} 100 ${cabezaY - 70} L96 ${cabezaY + 5}z`} fill={pelo} />;
    if (tipo === "rizos" || tipo === "afro") {
      const n = tipo === "afro" ? 0 : 13;
      const out: React.ReactNode[] = [];
      const r2 = rnd(sem + 3);
      for (let i = 0; i < n; i++) {
        const a = Math.PI * (1.05 + (0.9 * i) / (n - 1));
        const rH = p.cara === "angular" ? 100 : 120, top = p.cara === "angular" ? -80 : -55;
        out.push(<circle key={"a" + i} cx={rH * Math.cos(a)} cy={cabezaY + top + 100 * Math.sin(a)} r={(p.cara === "angular" ? 34 : 38) * (0.85 + 0.3 * r2())} fill={pelo} />);
      }
      for (let i = 0; i < 7; i++) out.push(<circle key={"b" + i} cx={(-85 + i * 28) * (p.cara === "angular" ? 0.85 : 1) + (r2() - 0.5) * 10} cy={cabezaY - (p.cara === "angular" ? 150 : 120) + (r2() - 0.5) * 22} r={36 + r2() * 10} fill={pelo} />);
      if (tipo === "afro") out.push(<path key="f" d={`M-120 ${cabezaY - 40} Q0 ${cabezaY - 120} 120 ${cabezaY - 40} Q0 ${cabezaY - 70} -120 ${cabezaY - 40}z`} fill={pelo} />);
      return <g>{out}</g>;
    }
    if (tipo === "largo") return <path d={`M-128 ${cabezaY + 10} Q-140 ${cabezaY - 150} 0 ${cabezaY - 135} Q140 ${cabezaY - 150} 128 ${cabezaY + 10} Q110 ${cabezaY - 70} 20 ${cabezaY - 85} Q-90 ${cabezaY - 80} -128 ${cabezaY + 10}z`} fill={pelo} />;
    if (tipo === "melena") return (
      <g stroke="#1d1220" strokeWidth={p.contorno ? p.contorno * 0.8 : 0} strokeLinejoin="round">
        <path d={`M-136 ${cabezaY + 150} Q-150 ${cabezaY - 30} -112 ${cabezaY - 112} Q-40 ${cabezaY - 168} 40 ${cabezaY - 150} Q128 ${cabezaY - 128} 138 ${cabezaY - 20} L140 ${cabezaY + 150} Q118 ${cabezaY + 160} 104 ${cabezaY + 140} Q112 ${cabezaY + 20} 92 ${cabezaY - 60} Q40 ${cabezaY - 96} -30 ${cabezaY - 104} Q-84 ${cabezaY - 40} -100 ${cabezaY + 40} Q-106 ${cabezaY + 120} -104 ${cabezaY + 142} Q-120 ${cabezaY + 160} -136 ${cabezaY + 150}z`} fill={pelo} />
        <path d={`M-20 ${cabezaY - 140} Q-60 ${cabezaY - 80} -112 ${cabezaY - 30}`} stroke={tono(pelo, 1.35)} strokeWidth={7} fill="none" strokeLinecap="round" />
        <path d={`M60 ${cabezaY - 130} Q110 ${cabezaY - 60} 118 ${cabezaY + 60}`} stroke={tono(pelo, 1.3)} strokeWidth={6} fill="none" strokeLinecap="round" />
      </g>
    );
    if (tipo === "coleta") return <path d={`M-124 ${cabezaY - 10} Q-125 ${cabezaY - 140} 0 ${cabezaY - 132} Q125 ${cabezaY - 140} 124 ${cabezaY - 10} Q95 ${cabezaY - 85} 0 ${cabezaY - 88} Q-95 ${cabezaY - 85} -124 ${cabezaY - 10}z`} fill={pelo} />;
    if (tipo === "peinado_atras") return <path d={`M-122 ${cabezaY - 20} Q-120 ${cabezaY - 145} 10 ${cabezaY - 140} Q130 ${cabezaY - 135} 124 ${cabezaY - 30} Q100 ${cabezaY - 105} -10 ${cabezaY - 100} Q-100 ${cabezaY - 95} -122 ${cabezaY - 20}z`} fill={pelo} />;
    if (tipo === "mono") return <g><path d={`M-120 ${cabezaY - 20} Q-120 ${cabezaY - 135} 0 ${cabezaY - 132} Q120 ${cabezaY - 135} 120 ${cabezaY - 20} Q60 ${cabezaY - 95} -120 ${cabezaY - 20}z`} fill={pelo} /><circle cx={0} cy={cabezaY - 150} r={42} fill={pelo} /></g>;
    // corto
    return <path d={`M-122 ${cabezaY - 15} Q-125 ${cabezaY - 140} 0 ${cabezaY - 135} Q125 ${cabezaY - 140} 122 ${cabezaY - 15} Q112 ${cabezaY - 75} 50 ${cabezaY - 92} Q-20 ${cabezaY - 70} -122 ${cabezaY - 15}z`} fill={pelo} />;
  };

  // ——— cara ———
  const cejas = () => {
    const y = cabezaY - 48;
    const k = an === "enojado" ? 1 : an === "triste" ? -1 : 0;
    const up = an === "sorpresa" ? -14 : 0;
    return (
      <g stroke={tono(pelo === PELO.canoso ? "#8b8b95" : pelo, 0.9)} strokeWidth={p.cara === "angular" ? 15 : 10} strokeLinecap="round" fill="none">
        <path d={`M-70 ${y + up - k * 6} Q-45 ${y + up - 12 + k * 4} -18 ${y + up + k * 10}`} />
        <path d={`M18 ${y + up + k * 10} Q45 ${y + up - 12 + k * 4} 70 ${y + up - k * 6}`} />
      </g>
    );
  };
  const ojos = () => p.ojosGrandes ? (
    <g stroke="none">
      {[-38, 38].map((dx) => {
        const cy = cabezaY - 4;
        const ang_ = p.cara === "angular";
        const ry = an === "sorpresa" ? 32 : ang_ ? 21 : 27, rx = ang_ ? 21 : 23;
        const mirada = 5 * Math.sign(g || 0.001) + (nombre === "senala" ? 4 : 0);
        // párpado superior: cuánto tapa (0 abierto, 1 cerrado)
        let tapa = an === "picaro" || an === "serio" ? 0.38 : an === "enojado" ? 0.32 : an === "triste" ? 0.28 : an === "sorpresa" ? 0 : ang_ ? 0.22 : 0.12;
        tapa = Math.max(tapa, parpadeo);
        const inclin = an === "enojado" ? (dx < 0 ? 1 : -1) * 0.35 : an === "triste" ? (dx < 0 ? -1 : 1) * 0.35 : 0;
        const top = cy - ry, lidY = top + 2 * ry * tapa;
        const id = `ojo${dx}${sem}`;
        return (
          <g key={dx}>
            <clipPath id={id}><ellipse cx={dx} cy={cy} rx={rx} ry={ry} /></clipPath>
            <ellipse cx={dx} cy={cy} rx={rx} ry={ry} fill="#fff" />
            <g clipPath={`url(#${id})`}>
              <circle cx={dx + mirada} cy={cy + 4} r={ang_ ? 12 : 14} fill="#5a3a22" />
              <circle cx={dx + mirada} cy={cy + 4} r={ang_ ? 7 : 8} fill="#140c08" />
              <circle cx={dx + mirada + 5} cy={cy - 2} r={4} fill="#fff" />
              <path d={`M${dx - rx - 4} ${top - 4} L${dx + rx + 4} ${top - 4} L${dx + rx + 4} ${lidY + inclin * (dx < 0 ? -22 : 22)} L${dx - rx - 4} ${lidY - inclin * (dx < 0 ? -22 : 22)}z`} fill={piel} />
              {an === "feliz" && <ellipse cx={dx} cy={cy + ry + 6} rx={rx + 4} ry={12} fill={piel} />}
            </g>
            <path d={`M${dx - rx - 2} ${lidY - inclin * (dx < 0 ? -22 : 22)} L${dx + rx + 2} ${lidY + inclin * (dx < 0 ? -22 : 22)}`} stroke={TINTA} strokeWidth={6} strokeLinecap="round" opacity={tapa > 0.05 ? 1 : 0} />
            <ellipse cx={dx} cy={cy} rx={rx} ry={ry} fill="none" stroke={TINTA} strokeWidth={p.contorno || 5} />
          </g>
        );
      })}
    </g>
  ) : (
    <g>
      {[-42, 42].map((dx) => (
        <g key={dx}>
          <ellipse cx={dx} cy={cabezaY + 2} rx={15} ry={Math.max(1.5, ojoRy)} fill="#1a1110" />
          {ojoRy > 8 && <circle cx={dx + 5} cy={cabezaY - 6} r={6} fill="#fff" />}
        </g>
      ))}
    </g>
  );
  const lentes = () => {
    if (!p.lentes || p.lentes === "no") return null;
    const sol = p.lentes === "sol";
    if (p.lentes === "gruesos") return (
      <g>
        {[-44, 44].map((dx) => <rect key={dx} x={dx - 38} y={cabezaY - 28} width={76} height={56} rx={10} fill="rgba(255,255,255,0.14)" stroke="#121218" strokeWidth={13} />)}
        <path d={`M-8 ${cabezaY - 10} L8 ${cabezaY - 10}`} stroke="#121218" strokeWidth={11} />
        <path d={`M-82 ${cabezaY - 18} L-118 ${cabezaY - 24} M82 ${cabezaY - 18} L118 ${cabezaY - 24}`} stroke="#121218" strokeWidth={9} strokeLinecap="round" />
      </g>
    );
    return (
      <g>
        {[-42, 42].map((dx) => <rect key={dx} x={dx - 34} y={cabezaY - 24} width={68} height={50} rx={18} fill={sol ? "#1b1b22" : "rgba(255,255,255,0.12)"} stroke="#1b1b22" strokeWidth={8} />)}
        <path d={`M-8 ${cabezaY - 4} L8 ${cabezaY - 4}`} stroke="#1b1b22" strokeWidth={8} />
        {sol && [-42, 42].map((dx) => <path key={"b" + dx} d={`M${dx - 20} ${cabezaY - 10} l14 -8`} stroke="#ffffff" strokeOpacity={0.5} strokeWidth={6} strokeLinecap="round" />)}
      </g>
    );
  };
  const nariz = Math.abs(p.giro ?? 0.3) > 0.15
    ? <path d={`M${4 * Math.sign(p.giro ?? 0.3)} ${cabezaY + 14} Q${24 * Math.sign(p.giro ?? 0.3)} ${cabezaY + 46} ${2 * Math.sign(p.giro ?? 0.3)} ${cabezaY + 52}`} stroke={pielS} strokeWidth={8} fill="none" strokeLinecap="round" />
    : <path d={`M-8 ${cabezaY + 42} Q0 ${cabezaY + 56} 10 ${cabezaY + 44}`} stroke={pielS} strokeWidth={8} fill="none" strokeLinecap="round" />;
  const bocaEl = () => {
    const y = cabezaY + 78;
    if (hablando) {
      if (visema === "M") return <path d={`M-30 ${y + 2} Q0 ${y + 8} 30 ${y + 2}`} stroke="#5b1f1a" strokeWidth={9} fill="none" strokeLinecap="round" />;
      if (visema === "O") return (
        <g><ellipse cx={0} cy={y + 4} rx={17} ry={20 * ab + 8} fill="#5b1f1a" /><ellipse cx={0} cy={y + 12} rx={9} ry={5} fill="#e06b6b" /></g>
      );
      if (visema === "E") return (
        <g><path d={`M-38 ${y - 4} Q0 ${y + 26} 38 ${y - 4} Q0 ${y + 4} -38 ${y - 4}z`} fill="#5b1f1a" /><path d={`M-30 ${y - 2} Q0 ${y + 8} 30 ${y - 2} L28 ${y + 4} Q0 ${y + 12} -28 ${y + 4}z`} fill="#fff" /></g>
      );
      if (visema === "F") return (
        <g><path d={`M-28 ${y} Q0 ${y + 14} 28 ${y} Q0 ${y + 4} -28 ${y}z`} fill="#5b1f1a" /><rect x={-18} y={y - 2} width={36} height={7} rx={3} fill="#fff" /></g>
      );
      const h = 10 + 34 * ab;
      return (
        <g>
          <ellipse cx={0} cy={y + 2} rx={30 - 6 * ab} ry={h / 2} fill="#5b1f1a" />
          <ellipse cx={0} cy={y + h / 2 - 4} rx={16} ry={Math.max(2, h / 5)} fill="#e06b6b" />
          <rect x={-20} y={y - h / 2 + 1} width={40} height={Math.min(10, h / 3)} rx={4} fill="#fff" />
        </g>
      );
    }
    if (an === "sorpresa") return <ellipse cx={0} cy={y + 4} rx={18} ry={24} fill="#5b1f1a" />;
    if (an === "enojado" || an === "serio") return <path d={`M-30 ${y + (an === "enojado" ? 10 : 4)} Q0 ${y - (an === "enojado" ? 8 : 0)} 30 ${y + (an === "enojado" ? 10 : 4)}`} stroke="#5b1f1a" strokeWidth={9} fill="none" strokeLinecap="round" />;
    if (an === "triste") return <path d={`M-28 ${y + 12} Q0 ${y - 6} 28 ${y + 12}`} stroke="#5b1f1a" strokeWidth={9} fill="none" strokeLinecap="round" />;
    if (an === "neutral") return <path d={`M-24 ${y + 4} L24 ${y + 4}`} stroke="#5b1f1a" strokeWidth={9} strokeLinecap="round" />;
    if (an === "picaro") return <path d={`M-30 ${y} Q5 ${y + 26} 34 ${y - 8}`} stroke="#5b1f1a" strokeWidth={9} fill="none" strokeLinecap="round" />;
    // feliz: sonrisa con dientes (como la referencia)
    return (
      <g>
        <path d={`M-55 ${y - 8} Q0 ${y + 50} 55 ${y - 8} Q0 ${y + 18} -55 ${y - 8}z`} fill="#5b1f1a" />
        <path d={`M-40 ${y - 2} Q0 ${y + 14} 40 ${y - 2} L36 ${y + 8} Q0 ${y + 22} -36 ${y + 8}z`} fill="#fff" />
      </g>
    );
  };
  const barba = () => {
    if (!p.barba || p.barba === "no") return null;
    const c = tono(pelo, 0.95);
    if (p.barba === "ligera") return (
      <g stroke="none">
        <path d={`M-102 ${cabezaY - 30} Q-106 ${cabezaY + 10} -98 ${cabezaY + 56} Q-90 ${cabezaY + 96} -52 ${cabezaY + 136} Q-28 ${cabezaY + 156} 0 ${cabezaY + 158} Q28 ${cabezaY + 156} 52 ${cabezaY + 136} Q90 ${cabezaY + 96} 98 ${cabezaY + 56} Q106 ${cabezaY + 10} 102 ${cabezaY - 30} L88 ${cabezaY - 30} Q86 ${cabezaY + 30} 70 ${cabezaY + 64} Q48 ${cabezaY + 96} 30 ${cabezaY + 104} Q0 ${cabezaY + 96} -30 ${cabezaY + 104} Q-48 ${cabezaY + 96} -70 ${cabezaY + 64} Q-86 ${cabezaY + 30} -88 ${cabezaY - 30}z`} fill={c} opacity={0.88} />
        <path d={`M-42 ${cabezaY + 64} Q0 ${cabezaY + 48} 42 ${cabezaY + 64} Q22 ${cabezaY + 60} 0 ${cabezaY + 62} Q-22 ${cabezaY + 60} -42 ${cabezaY + 64}z`} fill={c} opacity={0.9} />
        <path d={`M-16 ${cabezaY + 104} Q0 ${cabezaY + 120} 16 ${cabezaY + 104}z`} fill={c} opacity={0.9} />
      </g>
    );
    if (p.barba === "bigote") return <path d={`M-40 ${cabezaY + 64} Q0 ${cabezaY + 46} 40 ${cabezaY + 64} Q0 ${cabezaY + 60} -40 ${cabezaY + 64}z`} fill={c} />;
    if (p.barba === "candado") return <g fill={c}><path d={`M-40 ${cabezaY + 62} Q0 ${cabezaY + 48} 40 ${cabezaY + 62} Q0 ${cabezaY + 58} -40 ${cabezaY + 62}z`} /><path d={`M-24 ${cabezaY + 104} Q0 ${cabezaY + 140} 24 ${cabezaY + 104} Q0 ${cabezaY + 118} -24 ${cabezaY + 104}z`} /></g>;
    return <path d={`M-112 ${cabezaY + 10} Q-110 ${cabezaY + 120} 0 ${cabezaY + 132} Q110 ${cabezaY + 120} 112 ${cabezaY + 10} Q95 ${cabezaY + 70} 50 ${cabezaY + 70} Q0 ${cabezaY + 52} -50 ${cabezaY + 70} Q-95 ${cabezaY + 70} -112 ${cabezaY + 10}z`} fill={c} />;
  };

  // ——— torso ———
  const tw = 118 * ancho;
  const torso = (
    <g transform={`translate(0 ${caderaY}) scale(1 ${1 + resp}) translate(0 ${-caderaY})`}>
      {p.fisico === "atletico"
        ? <path d={`M${-tw * 0.86} ${caderaY + 10} Q${-tw * 0.95} ${hombroY + 160} ${-tw * 1.2} ${hombroY + 40} Q${-tw * 1.1} ${hombroY - 2} 0 ${hombroY - 4} Q${tw * 1.1} ${hombroY - 2} ${tw * 1.2} ${hombroY + 40} Q${tw * 0.95} ${hombroY + 160} ${tw * 0.86} ${caderaY + 10}z`} fill={ropa} />
        : <path d={`M${-tw} ${caderaY + 10} Q${-tw - 8} ${hombroY + 30} 0 ${hombroY} Q${tw + 8} ${hombroY + 30} ${tw} ${caderaY + 10}z`} fill={ropa} />}
      {p.fisico === "atletico" && <path d={`M${-tw * 0.55} ${hombroY + 120} Q0 ${hombroY + 150} ${tw * 0.55} ${hombroY + 120}`} stroke={tono(ropa, ropa === "#17151c" ? 2 : 0.75)} strokeWidth={5} fill="none" opacity={0.6} />}
      <path d={`M0 ${hombroY} Q${tw + 8} ${hombroY + 30} ${tw} ${caderaY + 10} L${tw * 0.45} ${caderaY + 10} Q${tw * 0.55} ${hombroY + 90} 0 ${hombroY + 12}z`} fill={ropaS} stroke="none" />
      {luzL !== 0 && <path d={`M${-luzL * tw} ${caderaY + 10} Q${-luzL * (tw + 8)} ${hombroY + 30} ${-luzL * 10} ${hombroY + 4} Q${-luzL * 30} ${hombroY + 150} ${-luzL * 8} ${caderaY + 10}z`} fill="#000" opacity={0.28} stroke="none" />}
      {luzL !== 0 && <path d={`M${luzL * (tw - 6)} ${caderaY} Q${luzL * (tw + 4)} ${hombroY + 40} ${luzL * 40} ${hombroY + 6}`} stroke="#fff3a0" strokeWidth={9} opacity={0.75} fill="none" strokeLinecap="round" />}
      <path d={`M${-tw * 0.5} ${caderaY - 30} Q${-tw * 0.2} ${caderaY - 60} 0 ${caderaY - 34}`} stroke={tono(ropa, ropa === "#17151c" ? 2.2 : 0.72)} strokeWidth={5} fill="none" opacity={0.7} />
      <path d={`M${tw * 0.15} ${caderaY - 24} Q${tw * 0.4} ${caderaY - 50} ${tw * 0.6} ${caderaY - 22}`} stroke={tono(ropa, ropa === "#17151c" ? 2.2 : 0.72)} strokeWidth={5} fill="none" opacity={0.7} />
      {Math.abs(g) > 0.05 && <path d={`M${-Math.sign(g) * tw} ${caderaY + 10} Q${-Math.sign(g) * (tw + 8)} ${hombroY + 30} ${-Math.sign(g) * tw * 0.55} ${hombroY + 8} L${-Math.sign(g) * (tw - 34 * Math.abs(g))} ${caderaY + 10}z`} fill={tono(ropa, ropa === "#17151c" ? 1.9 : 1.12)} opacity={0.55} stroke="none" />}
      {(p.ropa === "chaqueta" || p.ropa === "traje") && (
        <g>
          <path d={`M-34 ${hombroY + 4} L0 ${hombroY + 120} L34 ${hombroY + 4}z`} fill={p.colorInterior || "#f5f5f5"} />
          {p.ropa === "traje" && <path d={`M-10 ${hombroY + 20} L10 ${hombroY + 20} L16 ${hombroY + 130} L0 ${hombroY + 150} L-16 ${hombroY + 130}z`} fill={p.colorInterior === "#f5f5f5" || !p.colorInterior ? "#b91c1c" : "#1f2937"} />}
          <path d={`M-34 ${hombroY + 4} L-6 ${hombroY + 120} L-60 ${hombroY + 60}z`} fill={tono(ropa, 1.15)} />
          <path d={`M34 ${hombroY + 4} L6 ${hombroY + 120} L60 ${hombroY + 60}z`} fill={tono(ropa, 0.9)} />
        </g>
      )}
      {p.ropa === "sudadera" && <path d={`M-60 ${hombroY + 6} Q0 ${hombroY + 60} 60 ${hombroY + 6}`} stroke={tono(ropa, 0.75)} strokeWidth={14} fill="none" strokeLinecap="round" />}
      {p.ropa === "bata" && <path d={`M-6 ${hombroY + 10} L-6 ${caderaY + 10} M6 ${hombroY + 10} L6 ${caderaY + 10}`} stroke={tono(ropa, 0.8)} strokeWidth={6} />}
      {p.estampado && (
        <g stroke="none" transform={`translate(${-tw * 0.05 + 14 * g} ${hombroY + 150})`}>
          <circle r={34} fill="#8b5cf6" /><ellipse rx={56} ry={14} fill="none" stroke="#fbbf24" strokeWidth={7} transform="rotate(-20)" />
          <text y={70} textAnchor="middle" fontFamily="Poppins" fontWeight="700" fontSize={26} fill="#f5f5f5" letterSpacing="2">TRENDVERSO</text>
        </g>
      )}
      {p.cadena && <path d={`M${-40 + 10 * g} ${hombroY + 10} Q${10 * g} ${hombroY + 90} ${40 + 10 * g} ${hombroY + 10}`} stroke="#e9c46a" strokeWidth={7} fill="none" strokeDasharray="10 4" />}
      {p.pin && !p.estampado && (
        <g transform={`translate(${tw * 0.45} ${hombroY + 95})`}>
          <circle r={18} fill="#8b5cf6" />
          <ellipse rx={28} ry={8} fill="none" stroke="#f59e0b" strokeWidth={5} transform="rotate(-20)" />
        </g>
      )}
    </g>
  );
  const piernas = p.ropa === "vestido" ? (
    <g>
      <path d={`M${-tw - 10} ${caderaY + 120} L${-tw + 20} ${caderaY} L${tw - 20} ${caderaY} L${tw + 10} ${caderaY + 120}z`} fill={ropa} />
      {[-38, 38].map((dx) => <rect key={dx} x={dx - 18} y={caderaY + 110} width={36} height={-caderaY - 130} rx={18} fill={piel} />)}
      {[-38, 38].map((dx) => <ellipse key={"z" + dx} cx={dx + (dx > 0 ? 12 : -12)} cy={-14} rx={40} ry={20} fill={zap} />)}
    </g>
  ) : (
    <g>
      {/* cadera que une piernas y torso */}
      <path d={`M${-tw * 0.92} ${caderaY - 20} L${tw * 0.92} ${caderaY - 20} L${tw * 0.8} ${caderaY + 50} Q0 ${caderaY + 80} ${-tw * 0.8} ${caderaY + 50}z`} fill={pant} />
      {[-1, 1].map((s) => {
        const cerca = Math.sign(g) !== s;
        const fase = p.caminando ? Math.sin(t * 7 + (s > 0 ? Math.PI : 0)) : 0;
        const hipX = s * 40 + 8 * g, hipY = caderaY + 20;
        const largo = -caderaY - 20;
        const aMuslo = (fase * 24 * Math.PI) / 180;
        const kx = hipX + Math.sin(aMuslo) * largo * 0.5, ky = hipY + Math.cos(aMuslo) * largo * 0.5;
        const flex = p.caminando ? Math.max(0, -fase) * 0.5 : 0.06;
        const ax = kx + Math.sin(aMuslo - flex) * largo * 0.5 - (cerca ? 0 : 0), ay = Math.min((cerca ? 2 : -14) - 22, ky + Math.cos(aMuslo - flex) * largo * 0.5);
        const col = cerca ? pant : tono(pant, 0.82);
        const C = p.contorno || 0;
        return (
          <g key={s}>
            {C > 0 && <path d={`M${hipX} ${hipY} L${kx} ${ky} L${ax} ${ay}`} stroke={TINTA} strokeWidth={56 + 2 * C} strokeLinecap="round" strokeLinejoin="round" fill="none" />}
            <path d={`M${hipX} ${hipY} L${kx} ${ky} L${ax} ${ay}`} stroke={col} strokeWidth={56} strokeLinecap="round" strokeLinejoin="round" fill="none" />
            <path d={`M${kx - 14} ${ky - 6} Q${kx} ${ky + 8} ${kx + 14} ${ky - 6}`} stroke={tono(col, 0.75)} strokeWidth={5} fill="none" />
            {p.tenis ? (() => {
              const [base, panel, suela] = p.colorTenis || ["#f5f5f5", "#d62828", "#ffffff"];
              const fx = ax + 22 * g, fy = ay + 20, dir = Math.sign(g || 1);
              const alto = p.tenis === "altos";
              return (
                <g transform={`translate(${fx} ${fy}) scale(${dir} 1)`}>
                  <path d={`M-30 ${alto ? -46 : -20} L18 ${alto ? -46 : -20} Q30 -16 58 -6 Q70 2 64 14 L-40 14 Q-44 -10 -30 ${alto ? -46 : -20}z`} fill={cerca ? base : tono(base, 0.85)} />
                  <path d={`M-30 ${alto ? -44 : -18} L4 ${alto ? -44 : -18} L6 -6 L-36 -4z`} fill={cerca ? panel : tono(panel, 0.85)} />
                  <path d={`M26 -14 Q44 -8 60 -4 L62 6 L22 4z`} fill={cerca ? panel : tono(panel, 0.85)} />
                  <path d={`M-44 12 L66 12 L66 24 L-44 24z`} fill={suela} />
                  <path d={`M2 -40 L14 -32 M0 -30 L16 -22 M2 -20 L18 -12`} stroke="#1d1220" strokeWidth={3} strokeLinecap="round" />
                </g>
              );
            })() : <ellipse cx={ax + 22 * g + 6 * Math.sign(g || 1)} cy={ay + 20} rx={48} ry={22} fill={cerca ? zap : tono(zap, 1.4)} />}
          </g>
        );
      })}
    </g>
  );

  const flip = p.mira === -1 ? -1 : 1;
  const LEAN: Partial<Record<Pose, number>> = { senala: 4, senala_arriba: 2, presenta: 2, sorpresa: -4, explica: 1.5, encoge: -1, pensando: 1, celebra: -2, cruzados: -1.5 };
  const inclina = (LEAN[nombre] || 0) * Math.min(1, (t - desde) / 0.35) + Math.sin(t * 1.1 + sem) * 1.1;
  const esc = (p.escala || 1) * 1;
  return (
    <g transform={`translate(${p.x} ${p.y}) scale(${esc * flip} ${esc})`}>
      {p.sombra !== false && <ellipse cx={-luzL * 90} cy={4} rx={(luzL ? 230 : 150) * ancho} ry={26} fill="#000" opacity={luzL ? 0.3 : 0.22} stroke="none" />}
      <g transform={`rotate(${inclina} 0 0) translate(0 ${rebote})`} stroke={p.contorno ? TINTA : undefined} strokeWidth={p.contorno || undefined} strokeLinejoin="round">
        {piernas}
        {g >= 0 ? brazo(1, Rr, wave) : brazo(-1, L, -wave * 0.3)}
        {torso}
        <path d={`M${-30 + 10 * g} ${hombroY - 40} L${30 + 10 * g} ${hombroY - 40} L${38 + 10 * g} ${hombroY + 14} Q${10 * g} ${hombroY + 26} ${-38 + 10 * g} ${hombroY + 14}z`} fill={pielS} />
        <path d={`M${-46 + 10 * g} ${hombroY + 4} Q${10 * g} ${hombroY + 40} ${46 + 10 * g} ${hombroY + 4}`} stroke={tono(ropa, ropa === "#17151c" ? 2.2 : 0.7)} strokeWidth={9} fill="none" strokeLinecap="round" />
        <g transform={`rotate(${tilt} 0 ${hombroY - 20}) translate(0 ${hombroY - 20}) scale(${p.cabeza ?? 1}) translate(0 ${-(hombroY - 20)})`}>
          {peloAtras()}
          {g < 0.2 && <ellipse cx={oreja + 14 * Math.min(0, g)} cy={cabezaY + 10} rx={20} ry={28} fill={pielS} />}
          {g > -0.2 && <ellipse cx={-oreja + 14 * Math.max(0, g)} cy={cabezaY + 10} rx={20} ry={28} fill={piel} />}
          {p.cara === "angular"
            ? <path d={caraPath} fill={piel} />
            : <circle cx={0} cy={cabezaY} r={124} fill={piel} />}
          {p.cara === "angular" && <path d={`M-82 ${cabezaY + 8} Q-76 ${cabezaY + 30} -62 ${cabezaY + 40} M82 ${cabezaY + 8} Q76 ${cabezaY + 30} 62 ${cabezaY + 40}`} stroke={pielS} strokeWidth={6} fill="none" strokeLinecap="round" opacity={0.6} />}
          {p.cara === "angular" ? (
            <g stroke="none">
              <clipPath id={`cara${sem}`}><path d={caraPath} /></clipPath>
              <g clipPath={`url(#cara${sem})`}>
                {luzL === 0
                  ? <path d={`M30 ${cabezaY - 170} Q130 ${cabezaY} 30 ${cabezaY + 170} L200 ${cabezaY + 170} L200 ${cabezaY - 170}z`} fill={pielS} opacity={0.35} />
                  : <path d={`M${-luzL * 10} ${cabezaY - 170} Q${-luzL * 40} ${cabezaY} ${-luzL * 10} ${cabezaY + 170} L${-luzL * 200} ${cabezaY + 170} L${-luzL * 200} ${cabezaY - 170}z`} fill="#000" opacity={0.25} />}
              </g>
              {luzL !== 0 && <path d={`M${luzL * 50} ${cabezaY - 140} Q${luzL * 102} ${cabezaY - 100} ${luzL * 100} ${cabezaY - 10}`} stroke="#fff3a0" strokeWidth={8} fill="none" opacity={0.8} strokeLinecap="round" />}
            </g>
          ) : luzL === 0 ? <path d={`M0 ${cabezaY - 124} A124 124 0 0 1 0 ${cabezaY + 124} A92 124 0 0 0 0 ${cabezaY - 124}z`} fill={pielS} opacity={0.35} stroke="none" />
            : <g stroke="none">
                <path d={`M${-luzL * 20} ${cabezaY - 122} A124 124 0 0 ${luzL > 0 ? 0 : 1} ${-luzL * 20} ${cabezaY + 122} Q${-luzL * 10} ${cabezaY} ${-luzL * 20} ${cabezaY - 122}z`} fill="#000" opacity={0.25} />
                <path d={`M${luzL * 60} ${cabezaY - 104} A124 124 0 0 ${luzL > 0 ? 1 : 0} ${luzL * 104} ${cabezaY + 60}`} stroke="#fff3a0" strokeWidth={8} fill="none" opacity={0.8} strokeLinecap="round" />
              </g>}
          {p.contorno ? <path d={`M-70 ${cabezaY + 96} Q0 ${cabezaY + 138} 70 ${cabezaY + 96} Q0 ${cabezaY + 122} -70 ${cabezaY + 96}z`} fill={pielS} opacity={0.45} stroke="none" /> : null}
          <g transform={`translate(${28 * g} 0) translate(0 ${cabezaY}) scale(${1 - 0.1 * Math.abs(g)} 1) translate(0 ${-cabezaY})`}>
            {barba()}
            {p.tatuajeCara === "cruz" && <g stroke="none" fill="#1d2a3a" opacity={0.85}><rect x={-62} y={cabezaY + 30} width={6} height={22} rx={2} /><rect x={-68} y={cabezaY + 36} width={18} height={6} rx={2} /></g>}
            {ojos()}
            {cejas()}
            {nariz}
            {bocaEl()}
            {lentes()}
          </g>
          {peloFrente()}
          {p.boina && (
            <g stroke="#1d1220" strokeWidth={p.contorno || 0} strokeLinejoin="round">
              <path d={`M-132 ${cabezaY - 58} Q-140 ${cabezaY - 140} -20 ${cabezaY - 150} Q120 ${cabezaY - 156} 150 ${cabezaY - 92} Q166 ${cabezaY - 66} 150 ${cabezaY - 60} L-120 ${cabezaY - 56}z`} fill={p.boina} />
              <path d={`M20 ${cabezaY - 70} Q120 ${cabezaY - 84} 172 ${cabezaY - 62} Q176 ${cabezaY - 46} 150 ${cabezaY - 44} Q90 ${cabezaY - 54} 20 ${cabezaY - 52}z`} fill={tono(p.boina, 0.72)} />
              <path d={`M-80 ${cabezaY - 128} Q10 ${cabezaY - 146} 110 ${cabezaY - 118}`} stroke={tono(p.boina, 1.3)} strokeWidth={6} fill="none" strokeLinecap="round" />
            </g>
          )}
          {p.gorra && (
            <g>
              <path d={`M-126 ${cabezaY - 40} Q0 ${cabezaY - 205} 126 ${cabezaY - 40}z`} fill={p.gorra} />
              <path d={`M40 ${cabezaY - 48} Q150 ${cabezaY - 70} 190 ${cabezaY - 40} L120 ${cabezaY - 36}z`} fill={tono(p.gorra, 0.8)} />
            </g>
          )}
        </g>
        {g >= 0 ? brazo(-1, L, -wave * 0.3) : brazo(1, Rr, wave)}
      </g>
      {(p.reacciones || []).map((r, i) => {
        const k = (t - r.t) / 1.4;
        if (k < 0 || k > 1) return null;
        const sc = Math.min(1, k * 6) * (1 - Math.max(0, k - 0.8) * 5);
        const yy = cabezaY - 230 - k * 120;
        const sim = { "!": "!", "?": "?", corazon: "❤", risa: "😂", fuego: "🔥", idea: "💡" }[r.tipo];
        const esTexto = r.tipo === "!" || r.tipo === "?";
        return (
          <g key={i} transform={`translate(${70 * flip} ${yy}) scale(${sc * flip} ${sc})`}>
            {esTexto ? <text textAnchor="middle" fontFamily="Poppins" fontWeight="700" fontSize={150} fill="#fbbf24" stroke={TINTA} strokeWidth={8} paintOrder="stroke">{sim}</text>
              : <text textAnchor="middle" fontSize={120}>{sim}</text>}
          </g>
        );
      })}
    </g>
  );
};

// Público: fila de cabezas y hombros que reaccionan (rebotan / brazos arriba)
export const Publico: React.FC<{ t: number; y: number; n?: number; reaccion?: "nada" | "aplauso" | "sorpresa" | "celebra"; semilla?: number; ancho?: number }> = ({ t, y, n = 7, reaccion = "nada", semilla = 4, ancho = 1080 }) => {
  const R = rnd(semilla);
  const pieles = Object.values(PIEL);
  const pelos = Object.values(PELO).slice(0, 5);
  const ropas = ["#3b82f6", "#ef4444", "#22c55e", "#f59e0b", "#8b5cf6", "#ec4899", "#14b8a6", "#64748b"];
  const items = [];
  for (let i = 0; i < n; i++) {
    const x = (ancho / n) * (i + 0.5) + (R() - 0.5) * 30;
    const bob = reaccion === "nada" ? Math.sin(t * 1.5 + i) * 3 : -Math.abs(Math.sin(t * 7 + i * 1.3)) * (reaccion === "celebra" ? 26 : 12);
    const piel = pieles[Math.floor(R() * pieles.length)];
    const pelo = pelos[Math.floor(R() * pelos.length)];
    const ropa = ropas[Math.floor(R() * ropas.length)];
    const s = 0.85 + R() * 0.3;
    const brazos = reaccion === "celebra" || (reaccion === "sorpresa" && i % 2 === 0);
    items.push(
      <g key={i} transform={`translate(${x} ${y + bob}) scale(${s})`}>
        {brazos && [-1, 1].map((k) => <path key={k} d={`M${k * 55} -60 L${k * 80} -170`} stroke={ropa} strokeWidth={30} strokeLinecap="round" />)}
        {brazos && [-1, 1].map((k) => <circle key={"m" + k} cx={k * 82} cy={-178} r={18} fill={piel} />)}
        <path d="M-75 60 Q-80 -60 0 -70 Q80 -60 75 60z" fill={ropa} />
        <circle cx={0} cy={-120} r={56} fill={piel} />
        <path d={`M-56 -126 Q-58 -185 0 -182 Q58 -185 56 -126 Q30 -160 -56 -126z`} fill={pelo} />
        {reaccion === "sorpresa" ? <ellipse cx={0} cy={-96} rx={9} ry={12} fill="#5b1f1a" /> : <path d="M-14 -100 Q0 -88 14 -100" stroke="#5b1f1a" strokeWidth={5} fill="none" strokeLinecap="round" />}
        <circle cx={-18} cy={-124} r={6} fill="#1a1110" /><circle cx={18} cy={-124} r={6} fill="#1a1110" />
      </g>
    );
  }
  return <g>{items}</g>;
};
