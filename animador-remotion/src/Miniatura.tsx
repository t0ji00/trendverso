// Miniatura (thumbnail) de Trendverso: fondo de explosión de color, texto enorme de 2-5 palabras,
// insignia de serie y 1-3 personajes del kit con cara expresiva. Vertical (1080x1920, portada de
// Shorts/Reels/TikTok) u horizontal (1280x720, YouTube). Se renderiza con `remotion still`.
import React from "react";
import { AbsoluteFill, staticFile, continueRender, delayRender } from "remotion";
import { Personaje } from "./kit/Personaje";

type P = { look: any; pose?: string; animo?: string; reaccion?: string };
export type MiniProps = { ancho: number; alto: number; texto: string; resaltar?: string[]; insignia?: string; color?: string; icono?: string; personajes: P[] };

const NEGRO = "#0e0f1a", AMARILLO = "#ffd23f", BLANCO = "#ffffff";

const useFuente = () => {
  const [h] = React.useState(() => delayRender("fuente"));
  React.useEffect(() => {
    const f = new FontFace("PoppinsMini", `url(${staticFile("fonts/Poppins-Bold.ttf")})`, { weight: "700" });
    f.load().then((x) => { (document as any).fonts.add(x); continueRender(h); }).catch(() => continueRender(h));
  }, [h]);
};

// Ajusta cada línea al ancho disponible (aprox. 0.62 em por letra en Poppins Bold mayúsculas).
const Texto: React.FC<{ x: number; y: number; w: number; lineas: string[]; resaltar: string[]; max: number; ancla: "middle" | "start" }> = ({ x, y, w, lineas, resaltar, max, ancla }) => {
  let yy = y;
  return <g transform={`rotate(-3 ${x} ${y})`}>{lineas.map((l, i) => {
    const fs = Math.min(max, w / (Math.max(4, l.length) * 0.66)); yy += fs * (i === 0 ? 0.8 : 1.02);
    const pal = l.split(" ");
    return <text key={i} x={x} y={yy} textAnchor={ancla} fontFamily="PoppinsMini" fontWeight={700} fontSize={fs} stroke={NEGRO} strokeWidth={fs * 0.2} strokeLinejoin="round" paintOrder="stroke" letterSpacing={-fs * 0.02}>
      {pal.map((p, j) => <tspan key={j} fill={resaltar.some((r) => p.replace(/[^\wÁÉÍÓÚÑÜáéíóúñü0-9]/g, "").toUpperCase() === r.toUpperCase()) ? AMARILLO : BLANCO}>{p + (j < pal.length - 1 ? " " : "")}</tspan>)}
    </text>;
  })}</g>;
};

export const Miniatura: React.FC<MiniProps> = ({ ancho, alto, texto, resaltar = [], insignia, color = "#7c3aed", icono, personajes }) => {
  useFuente();
  const V = alto > ancho; const cx = V ? ancho / 2 : ancho * 0.72, cy = V ? alto * 0.62 : alto * 0.55;
  const lineas = texto.toUpperCase().split("|").map((s) => s.trim()).filter(Boolean);
  const ps = personajes.slice(0, 3);
  // posiciones de los personajes (cortados a la cintura: los pies quedan fuera del cuadro)
  const esc = V ? (ps.length > 1 ? 1.75 : 2.3) : (ps.length > 1 ? 0.84 : 1.05);
  const pos = V ? (ps.length === 1 ? [[ancho * 0.5]] : ps.length === 2 ? [[ancho * 0.22], [ancho * 0.8]] : [[ancho * 0.2], [ancho * 0.5], [ancho * 0.8]])
    : (ps.length === 1 ? [[ancho * 0.74]] : ps.length === 2 ? [[ancho * 0.66], [ancho * 0.89]] : [[ancho * 0.55], [ancho * 0.71], [ancho * 0.87]]);
  const pie = V ? alto + 780 * esc * 0.22 : alto + 780 * esc * 0.3;
  return <AbsoluteFill style={{ background: color }}>
    <svg viewBox={`0 0 ${ancho} ${alto}`} style={{ position: "absolute", inset: 0 }}>
      <defs>
        <radialGradient id="luz" cx={cx / ancho} cy={cy / alto} r="0.75"><stop offset="0%" stopColor="#ffffff" stopOpacity={0.55} /><stop offset="55%" stopColor={color} stopOpacity={0} /></radialGradient>
        <linearGradient id="sombra" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={NEGRO} stopOpacity={0.55} /><stop offset="35%" stopColor={NEGRO} stopOpacity={0} /></linearGradient>
        <pattern id="puntos" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="13" cy="13" r="4" fill={NEGRO} opacity={0.12} /></pattern>
        <filter id="borde"><feMorphology in="SourceAlpha" operator="dilate" radius={V ? 10 : 6} result="d" /><feFlood floodColor={BLANCO} /><feComposite in2="d" operator="in" result="b" />
          <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
      </defs>
      <rect width={ancho} height={alto} fill={color} />
      {[...Array(18)].map((_, i) => { const a = (i / 18) * Math.PI * 2, b = a + Math.PI / 18, R = Math.max(ancho, alto) * 1.5;
        return <path key={i} d={`M${cx} ${cy} L${cx + Math.cos(a) * R} ${cy + Math.sin(a) * R} L${cx + Math.cos(b) * R} ${cy + Math.sin(b) * R}Z`} fill={NEGRO} opacity={0.13} />; })}
      <rect width={ancho} height={alto} fill="url(#puntos)" /><rect width={ancho} height={alto} fill="url(#luz)" /><rect width={ancho} height={alto} fill="url(#sombra)" />
      <g filter="url(#borde)">{ps.map((p, i) => <Personaje key={i} {...p.look} contorno={6} ojosGrandes t={0.6} x={pos[i][0]} y={pie} escala={esc}
        poses={[{ t: 0, pose: (p.pose || (i === 0 ? "senala_arriba" : "sorpresa")) as any }]} animo={(p.animo || "sorpresa") as any} mira={pos[i][0] > cx ? -1 : 1} sombra={false}
        reacciones={p.reaccion ? [{ t: 0, tipo: p.reaccion }] : undefined} />)}</g>
      {icono && <text x={V ? ancho * 0.88 : ancho * 0.5} y={V ? alto * 0.075 : alto * 0.3} textAnchor="middle" fontSize={V ? 150 : 110} transform={`rotate(12 ${V ? ancho * 0.88 : ancho * 0.5} ${V ? alto * 0.075 : alto * 0.3})`}>{icono}</text>}
      {!!insignia && <g transform={`translate(${V ? ancho / 2 : 40} ${V ? 120 : 52})`}>
        {(() => { const fs = V ? 46 : 30; const w = insignia.length * fs * 0.62 + fs * 1.4; return <g transform={V ? `translate(${-w / 2} 0)` : ""}>
          <rect width={w} height={fs * 1.7} rx={fs * 0.85} fill="#e11d48" stroke={NEGRO} strokeWidth={6} />
          <text x={w / 2} y={fs * 1.17} textAnchor="middle" fontFamily="PoppinsMini" fontWeight={700} fontSize={fs} fill={BLANCO}>{insignia.toUpperCase()}</text></g>; })()}</g>}
      <Texto x={V ? ancho / 2 : 40} y={V ? 230 : 120} w={V ? ancho * 0.86 : ancho * 0.5} lineas={lineas} resaltar={resaltar} max={V ? 190 : 120} ancla={V ? "middle" : "start"} />
    </svg>
  </AbsoluteFill>;
};
