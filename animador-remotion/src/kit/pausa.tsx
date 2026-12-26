// PAUSA RÁPIDA (el autor, 24 dic 2026; aprobada en «Spider-Man sin edificios» 3D). Úsala en TODOS los videos, en la frase que pide like y seguir.
// La imagen se congela en el mejor momento, pierde color, sale ⏸ grande que se encoge, corazón en «like», ícono azul en «sígueme», ▶ y todo sigue.
//
//   import { PausaRapida, tiempoPausa } from "../kit/pausa";
//   const t = frame / 30;
//   const tv = tiempoPausa(t, plan.pausa);              // segundo VISUAL: se queda quieto durante la pausa
//   <PausaRapida t={t} p={plan.pausa}> <MisEscenas t={tv} /> </PausaRapida>
//   <Subtitulos t={t} />                                 // los subtítulos van FUERA y con t normal
//
// plan.pausa = { t0, t1, like, sigue } en segundos (puede ser null: entonces no hace nada).
import React from "react";
import { AbsoluteFill } from "remotion";

export type Pausa = { t0: number; t1: number; like: number; sigue: number } | null | undefined;
const cl = (x: number) => Math.max(0, Math.min(1, x));
const su = (x: number) => { const u = cl(x); return u * u * (3 - 2 * u); };
const reb = (x: number) => { const u = cl(x); return 1 + 2.7 * (u - 1) ** 3 + 1.7 * (u - 1) ** 2; };
const mix = (a: number, b: number, u: number) => a + (b - a) * u;
const CORAZON = "M0 46C-95 -12 -46 -72 0 -26C46 -72 95 -12 0 46Z";

/** Segundo visual: durante la pausa la escena se queda en t0. Al terminar vuelve al tiempo real (haz que la escena siguiente retome la misma acción). */
export const tiempoPausa = (t: number, p: Pausa) => (p && t >= p.t0 && t < p.t1 ? p.t0 : t);

export const PausaRapida: React.FC<{ t: number; p: Pausa; children?: React.ReactNode }> = ({ t, p, children }) => {
  if (!p || t < p.t0 || t >= p.t1) return <AbsoluteFill>{children}</AbsoluteFill>;
  const s = t - p.t0;
  const dur = p.t1 - p.t0;
  const fin = 1 - su((t - (p.t1 - 0.28)) / 0.24);           // 1 → 0 al reanudar
  const k = su(s / 0.18) * fin;
  const z = 1 + 0.045 * su(s / (dur * 0.9)) * fin;
  const corta = dur < 3.2;                                    // pausa corta: todo un poco más rápido
  const u = su((s - (corta ? 0.45 : 0.75)) / (corta ? 0.35 : 0.5));
  const play = cl((t - (p.t1 - 0.3)) / 0.22);
  const g = mix(1.75, 0.62, u) * (0.7 + 0.3 * reb(s / 0.22));
  const al = cl(s / 0.06) * (1 - su((t - (p.t1 - 0.05)) / 0.05));
  const a = t - (p.like - 0.04);
  const b = t - (p.sigue - 0.04);
  const kh = a > 0 ? reb(a / 0.28) * (1 + 0.06 * Math.sin(a * 14) * Math.exp(-a * 3)) : 0;
  const kb = b > 0 ? Math.max(0.01, reb(b / 0.25)) : 0;
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ filter: `grayscale(${(0.78 * k).toFixed(3)}) brightness(${(1 - 0.4 * k).toFixed(3)})`, transform: `scale(${z.toFixed(5)})`, transformOrigin: "50% 45%" }}>{children}</AbsoluteFill>
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
        <g transform={`translate(540 ${mix(700, 300, u).toFixed(1)}) scale(${g.toFixed(4)})`} opacity={al}>
          <circle r={150} fill="#000" opacity={0.42} />
          {play < 0.5
            ? [-40, 40].map((x) => { const w = 48 * (1 - play * 2); return <rect key={x} x={x - w / 2} y={-72} width={w} height={144} rx={Math.min(12, w / 2)} fill="#fff" />; })
            : <path d="M-48 -76L82 0L-48 76Z" fill="#fff" stroke="#fff" strokeWidth={16} strokeLinejoin="round" transform={`scale(${reb(play * 2 - 1).toFixed(3)})`} />}
        </g>
        {a > 0 && (
          <g transform="translate(375 700)" opacity={fin}>
            {Array.from({ length: 9 }, (_, i) => {
              const q = cl(a / 0.95 - 0.03 * i);
              if (q <= 0 || q >= 1) return null;
              const an = -Math.PI / 2 + (i - 4) * 0.36;
              const r = 95 + 240 * (1 - (1 - q) ** 3);
              return <path key={i} d={CORAZON} fill="#F5293F" opacity={1 - q} transform={`translate(${(Math.cos(an) * r).toFixed(1)} ${(Math.sin(an) * r - 60 * q).toFixed(1)}) scale(${(0.24 + 0.14 * (i % 3)).toFixed(2)})`} />;
            })}
            <path d={CORAZON} fill="#F5293F" stroke="#fff" strokeWidth={6.6} transform={`scale(${(1.65 * kh).toFixed(4)})`} />
          </g>
        )}
        {b > 0 && (
          <g transform={`translate(715 700) scale(${kb.toFixed(4)})`} opacity={fin}>
            <circle r={118} fill="#1F85FA" stroke="#fff" strokeWidth={10} />
            <circle cx={-18} cy={-30} r={32} fill="#fff" />
            <path d="M-74 62A56 56 0 0 1 38 62Z" fill="#fff" />
            <path d="M62 -34V14M38 -10H86" stroke="#fff" strokeWidth={14} strokeLinecap="round" />
          </g>
        )}
      </svg>
    </AbsoluteFill>
  );
};
