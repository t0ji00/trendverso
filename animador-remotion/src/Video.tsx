// Renderiza un "plan" JSON (tomas, personajes, tarjetas, objetos, subtítulos) con el kit plano moderno.
import React from "react";
import { AbsoluteFill, Audio, Img, staticFile, useCurrentFrame, useVideoConfig, continueRender, delayRender } from "remotion";
import { Personaje, Publico, PersonajeProps, Pose, Animo } from "./kit/Personaje";
import { Fondo, Objeto, TipoFondo, TipoObjeto } from "./kit/Fondos";
import { Tarjeta, Subtitulos, Palabra, TextoAjustado } from "./kit/Texto";

const TextoAjustadoGrande: React.FC<{ texto: string }> = ({ texto }) => (
  <TextoAjustado texto={texto} x={0} y={0} maxAncho={980} maxPx={190} maxLineas={2} color="#fbbf24" borde="#1d1220" minPx={60} />
);
import { W, H } from "./kit/estilo";

export interface PlanPersonaje extends Partial<PersonajeProps> {
  id: string; x: number; y?: number; escala?: number; poses?: { t: number; pose: Pose }[]; animo?: Animo;
  animos?: { t: number; animo: Animo }[]; habla?: any; entra?: "abajo" | "izquierda" | "derecha" | "pop" | "camina_izq" | "camina_der";
}
export interface Toma {
  t0: number; t1: number;
  fondo: { tipo: TipoFondo; color?: string; color2?: string; carteles?: string[]; encuadre?: number };
  transicion?: "zoom" | "barrido" | "deslizar" | "corte" | "planeta" | "destello";
  camara?: "acerca" | "aleja" | "paneo" | "quieta" | "cara";
  companero?: boolean;
  personajes?: PlanPersonaje[];
  publico?: { y?: number; reaccion?: "nada" | "aplauso" | "sorpresa" | "celebra"; desde?: number; n?: number };
  tarjetas?: { at: number; hasta?: number; texto: string; sub?: string; x?: number; y: number; ancho?: number; color?: string; colorTexto?: string; estilo?: any; resaltar?: string[]; giro?: number }[];
  objetos?: { tipo: TipoObjeto; at?: number; x: number; y: number; escala?: number; color?: string; texto?: string; datos?: any }[];
  sacudida?: number[]; // instantes de golpe de cámara
}
export interface Plan {
  audio?: string; duracion: number; palabras: Palabra[]; reparto: Record<string, Partial<PersonajeProps>>;
  tomas: Toma[]; claves?: string[]; marca?: string; subtitulos?: boolean; titulo?: string; seguir?: boolean;
}

const useFuentes = () => {
  const [h] = React.useState(() => delayRender("fuentes"));
  React.useEffect(() => {
    const fs = [
      new FontFace("Poppins", `url(${staticFile("fonts/Poppins-Bold.ttf")})`, { weight: "700" }),
      new FontFace("Inter", `url(${staticFile("fonts/Inter-SemiBold.otf")})`, { weight: "600" }),
    ];
    Promise.all(fs.map((f) => f.load())).then((ls) => { ls.forEach((f) => (document as any).fonts.add(f)); continueRender(h); }).catch(() => continueRender(h));
  }, [h]);
};

const entrada = (k: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, k)), 3);

const TomaVista: React.FC<{ toma: Toma; plan: Plan; t: number }> = ({ toma, plan, t }) => {
  const dur = toma.t1 - toma.t0;
  const lt = t - toma.t0;
  const k = entrada(lt / 0.35);
  const cam = toma.camara || "acerca";
  let z = cam === "acerca" ? 1 + 0.06 * (lt / dur) : cam === "aleja" ? 1.08 - 0.06 * (lt / dur) : 1.03;
  let px = cam === "paneo" ? -30 + 60 * (lt / dur) : 0;
  let py = 0;
  if (cam === "cara" && (toma.personajes || []).length) {
    const c0 = toma.personajes![0];
    const k = entrada((lt - 0.2) / 0.45);
    const hx = c0.x, hy = (c0.y ?? 1500) - 600 * (c0.escala ?? 1);
    z = 1 + 0.75 * k;
    px = (540 - hx) * k;
    py = (900 - hy) * k;
  }
  for (const s0 of toma.sacudida || []) if (t >= s0 && t < s0 + 0.5) z *= 1 + 0.07 * Math.sin(((t - s0) / 0.5) * Math.PI);
  let shake = 0;
  for (const s of toma.sacudida || []) if (t >= s && t < s + 0.3) shake = Math.sin((t - s) * 80) * 14 * (1 - (t - s) / 0.3);
  const tr = toma.transicion || "zoom";
  const entT = tr === "barrido" ? `translate(${(1 - k) * W} 0)` : tr === "deslizar" ? `translate(0 ${(1 - k) * H * 0.6})` : tr === "zoom" ? `translate(540 960) scale(${1.25 - 0.25 * k}) translate(-540 -960)` : "";
  const habla = (pp: PlanPersonaje): any[] =>
    pp.habla === false ? [] : plan.palabras.filter((w) => w.t0 >= toma.t0 - 0.05 && w.t0 < toma.t1).map((w) => [w.t0, w.t1, w.w] as any);
  return (
    <g opacity={tr === "zoom" || tr === "corte" ? Math.min(1, lt / 0.2 + (tr === "corte" ? 1 : 0)) : 1} transform={entT}>
      <g transform={`translate(${540 + px + shake} ${960 + py}) scale(${z}) translate(-540 -960)`}>
        <Fondo tipo={toma.fondo.tipo} color={toma.fondo.color} color2={toma.fondo.color2} carteles={toma.fondo.carteles} encuadre={toma.fondo.encuadre} t={t} />
        {(toma.objetos || []).map((o, i) => <Objeto key={i} {...o} t={t} at={o.at ?? toma.t0 + 0.2} />)}
        {(toma.personajes || []).map((pp, i) => {
          const base = plan.reparto[pp.id] || {};
          const ent = pp.entra || "abajo";
          const ke = entrada((lt - 0.1 * i) / 0.45);
          const camina = ent === "camina_izq" || ent === "camina_der";
          const kc = Math.min(1, Math.max(0, (lt - 0.1 * i) / 1.4));
          const dx = camina ? (ent === "camina_izq" ? -1 : 1) * (1 - kc) * 900
            : ent === "izquierda" ? -(1 - ke) * 700 : ent === "derecha" ? (1 - ke) * 700 : 0;
          const dy = ent === "abajo" ? (1 - ke) * 500 : 0;
          const sc = ent === "pop" ? ke : 1;
          const luz = (pp as any).luz ?? (toma.fondo.tipo === "cuarto" || toma.fondo.tipo === "set" ? 1 : 0);
          return (
            <g key={pp.id + i} transform={`translate(${dx} ${dy})`}>
              <Personaje {...(base as any)} {...(pp as any)} luz={luz} caminando={camina && kc < 1} t={t} x={pp.x} y={pp.y ?? 1500} escala={(pp.escala ?? 1) * sc} habla={habla(pp)}
                mira={camina && kc < 1 ? (ent === "camina_izq" ? 1 : -1) : pp.mira} />
            </g>
          );
        })}
        {toma.companero && (toma.personajes || []).length > 0 && (() => {
          const c0 = toma.personajes![0];
          const lado = c0.x < 540 ? 1 : -1;
          const k = entrada((lt - 0.3) / 0.5);
          const fx = c0.x + lado * 300 * (c0.escala ?? 1), fy = (c0.y ?? 1500) - 760 * (c0.escala ?? 1) + Math.sin(t * 2.4) * 18;
          const hablaAhora = plan.palabras.some((w) => t >= w.t0 && t <= w.t1);
          return (
            <g transform={`translate(${fx} ${fy}) scale(${0.9 * k}) rotate(${Math.sin(t * 1.7) * 8})`} stroke="#1d1220" strokeWidth={5}>
              <ellipse rx={92} ry={22} fill="none" stroke="#fbbf24" strokeWidth={10} transform="rotate(-18)" />
              <circle r={58} fill="#8b5cf6" />
              <path d="M-58 0 a58 58 0 0 0 116 0 a58 20 0 0 1 -116 0z" fill="#7c3aed" stroke="none" />
              {[-20, 20].map((dx) => <g key={dx}><ellipse cx={dx} cy={-8} rx={11} ry={14} fill="#fff" /><circle cx={dx - lado * 3} cy={-6} r={6} fill="#1d1220" stroke="none" /></g>)}
              <path d={hablaAhora ? "M-14 16 Q0 30 14 16z" : "M-12 18 Q0 26 12 18"} fill={hablaAhora ? "#5b1f1a" : "none"} />
            </g>
          );
        })()}
        {toma.publico && t >= (toma.publico.desde ?? toma.t0) && (
          <g transform={`translate(0 ${(1 - entrada((t - (toma.publico.desde ?? toma.t0)) / 0.4)) * 300})`}>
            <Publico t={t} y={toma.publico.y ?? 1800} n={toma.publico.n ?? 7} reaccion={toma.publico.reaccion} />
          </g>
        )}
      </g>
      {/* tarjetas fuera del zoom de cámara: siempre caben en pantalla */}
      {(toma.tarjetas || []).map((c, i) => <Tarjeta key={i} {...c} t={t} />)}
    </g>
  );
};

export const Video: React.FC<{ plan: Plan }> = ({ plan }) => {
  useFuentes();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  // título de la serie grande al inicio (lo primero que se ve): "Camino a Doomsday Cap. 4 | ..." -> CAMINO A DOOMSDAY + CAPÍTULO 4
  const mSerie = (plan.titulo || "").match(/^(.*?)\s*(?:[-·|:]\s*)?cap(?:í|i)?(?:tulo)?\.?\s*(\d+)/i);
  const serie = mSerie && mSerie[1].trim().length > 3 ? { nombre: mSerie[1].replace(/[|·:-]+$/, "").trim(), cap: mSerie[2] } : null;
  const INTRO = Math.min(2.4, plan.palabras.length ? plan.palabras[0].t0 : 2.4);
  if (serie && plan.tomas.length) {
    const t0 = plan.tomas[0];
    t0.tarjetas = (t0.tarjetas || []).map((c) => (c.at < INTRO ? { ...c, at: INTRO } : c));
  }
  const actual = plan.tomas.filter((x) => t >= x.t0 && t < x.t1 + 0.0001);
  const toma = actual[actual.length - 1] || plan.tomas[plan.tomas.length - 1];
  const idx = plan.tomas.indexOf(toma);
  const prev = idx > 0 ? plan.tomas[idx - 1] : null;
  const enTransicion = prev && t - toma.t0 < 0.35 && (toma.transicion || "zoom") !== "corte";
  return (
    <AbsoluteFill style={{ backgroundColor: "#111" }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {enTransicion && prev && <TomaVista toma={prev} plan={plan} t={t} />}
        <TomaVista toma={toma} plan={plan} t={t} />
        {prev && toma.transicion === "planeta" && t - toma.t0 < 0.6 && (() => {
          const k = (t - toma.t0 + 0.3) / 0.9;
          const x = -500 + 2100 * k;
          return <g transform={`translate(${x} 960)`}><circle r={760} fill="#8b5cf6" /><ellipse rx={1100} ry={180} fill="none" stroke="#fbbf24" strokeWidth={60} transform="rotate(-18)" /></g>;
        })()}
        {toma.transicion === "destello" && t - toma.t0 < 0.3 && <rect width={W} height={H} fill="#fff" opacity={1 - (t - toma.t0) / 0.3} />}
        {serie && t < INTRO + 0.35 && (() => {
          const kin = Math.min(1, t / 0.35), kout = t > INTRO ? 1 - (t - INTRO) / 0.35 : 1;
          const sc = (1.25 - 0.25 * kin) * Math.max(0, kout);
          return (
            <g opacity={Math.max(0, kout)}>
              <rect width={W} height={H} fill="#0b0716" opacity={0.55 * kin} />
              <g transform={`translate(540 760) scale(${sc}) rotate(-3)`}>
                <TextoAjustadoGrande texto={serie.nombre.toUpperCase()} />
              </g>
              <g transform={`translate(540 1060) scale(${Math.max(0, kout) * Math.min(1, Math.max(0, (t - 0.35) / 0.3))})`}>
                <rect x={-230} y={-55} width={460} height={110} rx={55} fill="#ef476f" stroke="#1d1220" strokeWidth={6} />
                <text x={0} y={20} textAnchor="middle" fontFamily="Poppins" fontWeight="700" fontSize={62} fill="#fff">CAPÍTULO {serie.cap}</text>
              </g>
            </g>
          );
        })()}
        <rect x={0} y={0} width={W * Math.min(1, t / plan.duracion)} height={10} fill="#fbbf24" />
        {plan.seguir !== false && t > plan.duracion - 3.2 && (() => {
          const k = Math.min(1, (t - (plan.duracion - 3.2)) / 0.4);
          const tap = Math.max(0, Math.sin((t - (plan.duracion - 2.4)) * 6));
          const pressed = t > plan.duracion - 1.9;
          return (
            <g transform={`translate(540 1250) scale(${k * (1 - 0.06 * tap)})`}>
              <rect x={-230} y={-62} width={460} height={124} rx={62} fill={pressed ? "#22c55e" : "#ef4444"} stroke="#1d1220" strokeWidth={6} />
              <text x={0} y={14} textAnchor="middle" fontFamily="Poppins" fontWeight="700" fontSize={58} fill="#fff">{pressed ? "✓ SIGUIENDO" : "+ SEGUIR"}</text>
              {!pressed && <g transform={`translate(${130} ${50 - tap * 20})`}><path d="M0 0 L0 70 L18 54 L30 82 L42 76 L30 50 L52 50z" fill="#fff" stroke="#1d1220" strokeWidth={5} /></g>}
            </g>
          );
        })()}
        {plan.subtitulos !== false && <Subtitulos t={t} palabras={plan.palabras} clave={plan.claves} />}
      </svg>
      {plan.marca && <Img src={staticFile(plan.marca)} style={{ position: "absolute", top: 40, right: 40, width: 300, opacity: 0.85 }} />}
      {plan.audio && <Audio src={staticFile(plan.audio)} />}
    </AbsoluteFill>
  );
};
