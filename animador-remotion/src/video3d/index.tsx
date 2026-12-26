// Montaje de los videos 3D completos: cuadros de Blender (base.mp4) + pausa rápida + subtítulos + cierre. No depende de src/libre.
import React from "react";
import { AbsoluteFill, Audio, Composition, Freeze, Img, OffthreadVideo, continueRender, delayRender, registerRoot, staticFile, useCurrentFrame } from "remotion";
import { PausaRapida } from "../kit/pausa";

const cl = (x: number) => Math.max(0, Math.min(1, x));
const su = (x: number) => { const u = cl(x); return u * u * (3 - 2 * u); };
const reb = (x: number) => { const u = cl(x); return 1 + 2.7 * (u - 1) ** 3 + 1.7 * (u - 1) ** 2; };
type P = { w: string; t0: number; t1: number };
const CORTAS = new Set("y un una en de que tu el la a si sin los las lo se tú no al del muy hay the me te su es con por".split(" "));
const limpia = (w: string) => w.replace(/[.,;:]+$/g, "");

function grupos(ws: P[]) {
  const G: P[][] = [];
  let g: P[] = [];
  for (const p of ws) {
    const largo = g.map((x) => x.w).join(" ").length + 1 + p.w.length;
    if (g.length && (largo > 19 || g.length >= 4 || p.t0 - g[g.length - 1].t1 > 0.45)) { G.push(g); g = []; }
    g.push(p);
    if (/[.,:;?!]$/.test(p.w)) { G.push(g); g = []; }
  }
  if (g.length) G.push(g);
  for (let i = 0; i < G.length - 1; i++)
    while (G[i].length > 1 && CORTAS.has(G[i][G[i].length - 1].w.toLowerCase().replace(/^[¿¡]/, "")) && G[i + 1].map((x) => x.w).join(" ").length < 21 && G[i + 1][0].t0 - G[i][G[i].length - 1].t1 < 0.3)
      G[i + 1].unshift(G[i].pop() as P);
  return G.map((x, i) => ({ ws: x, a: x[0].t0 - 0.04, b: i + 1 < G.length ? Math.min(x[x.length - 1].t1 + 0.35, G[i + 1][0].t0 - 0.04) : x[x.length - 1].t1 + 0.3 }));
}
let med: CanvasRenderingContext2D | null = null;
const ancho = (s: string, f: number) => { med = med || document.createElement("canvas").getContext("2d")!; med.font = `700 ${f}px Poppins3D`; return med.measureText(s).width; };

const Subs: React.FC<{ t: number; G: ReturnType<typeof grupos>; y: number }> = ({ t, G, y }) => {
  const g = G.find((x) => t >= x.a && t < x.b);
  if (!g) return null;
  const ws = g.ws.map((x) => limpia(x.w));
  let f = 74, es = 34;
  let an = ws.map((w) => ancho(w, f));
  let tot = an.reduce((a, b) => a + b, 0) + es * (ws.length - 1);
  if (tot > 900) { const k = 900 / tot; f *= k; es *= k; an = an.map((x) => x * k); tot = 900; }
  let act = 0;
  g.ws.forEach((x, i) => { if (t >= x.t0 - 0.03) act = i; });
  const u = 0.9 + 0.1 * reb((t - g.a) / 0.16);
  let x = -tot / 2;
  return (
    <g transform={`translate(540 ${y}) scale(${u.toFixed(4)})`} fontFamily="Poppins3D" fontWeight={700} fontSize={f} textAnchor="middle" strokeLinejoin="round">
      {ws.map((w, i) => {
        const cx = x + an[i] / 2; x += an[i] + es;
        const on = i === act;
        const k = on ? 1 + 0.07 * su((t - g.ws[i].t0 + 0.03) / 0.08) : 1;
        return (
          <g key={i} transform={`translate(${cx.toFixed(1)} 0) scale(${k.toFixed(4)})`}>
            <text y={5} fill="none" stroke="#000" strokeOpacity={0.35} strokeWidth={20}>{w}</text>
            <text fill={on ? "#FFD140" : "#FFFFFF"} stroke="#070E13" strokeWidth={15} style={{ paintOrder: "stroke" }}>{w}</text>
          </g>
        );
      })}
    </g>
  );
};

const Red: React.FC<{ r: string }> = ({ r }) => {
  if (r === "yt") return <g><rect x={-50} y={-35} width={100} height={70} rx={20} fill="#F00" /><path d="M-13 -18L20 0L-13 18Z" fill="#fff" /></g>;
  if (r === "ig") return (
    <g><defs><radialGradient id="ig3" cx="0.25" cy="1.02" r="1.3"><stop offset="0" stopColor="#FDDC75" /><stop offset="0.25" stopColor="#FA7E1E" /><stop offset="0.55" stopColor="#D62976" /><stop offset="0.85" stopColor="#962FBF" /><stop offset="1" stopColor="#4F5BD5" /></radialGradient></defs>
      <rect x={-50} y={-50} width={100} height={100} rx={25} fill="url(#ig3)" /><rect x={-30} y={-30} width={60} height={60} rx={18} fill="none" stroke="#fff" strokeWidth={7} /><circle r={14} fill="none" stroke="#fff" strokeWidth={7} /><circle cx={17} cy={-17} r={4.5} fill="#fff" /></g>
  );
  if (r === "fb") return <g><clipPath id="fb3"><circle r={50} /></clipPath><circle r={50} fill="#1877F2" /><path clipPath="url(#fb3)" d="M7 52V6H22L25 -11H7V-20Q7 -29 17 -29H26V-44Q20 -45 10 -45Q-11 -45 -11 -22V-11H-25V6H-11V52Z" fill="#fff" /></g>;
  const n = (c: string, d: number) => <g key={d} transform={`translate(${d} ${d})`} fill="none" stroke={c} strokeWidth={11}><circle cx={-7} cy={14} r={14} /><path d="M7 15V-32C9 -18 18 -12 29 -12" /></g>;
  return <g><rect x={-50} y={-50} width={100} height={100} rx={22} fill="#000" />{n("#25F4EE", -3)}{n("#FE2C55", 3)}{n("#fff", 0)}</g>;
};

const Cierre: React.FC<{ t: number; a: number; sigue: number; usuario: string }> = ({ t, a, sigue, usuario }) => {
  const s = t - a;
  if (s < 0) return null;
  const k = 1 - (1 - cl(s / 0.4)) ** 3;
  const Y = 1392 + 90 * (1 - k);
  const on = su((t - sigue) / 0.2);
  const baja = su((t - sigue + 0.1) / 0.1) * (1 - su((t - sigue - 0.02) / 0.2));
  const p = cl((t - sigue) / 0.5);
  return (
    <g opacity={k}>
      <rect x={76} y={Y - 164} width={928} height={306} rx={44} fill="#000" opacity={0.35} />
      <rect x={76} y={Y - 176} width={928} height={306} rx={44} fill="#070E13" fillOpacity={0.95} stroke="#8FB3C0" strokeOpacity={0.4} strokeWidth={3} />
      {["yt", "ig", "fb", "tt"].map((r, i) => { const q = reb((s - 0.22 - i * 0.08) / 0.3); return s > 0.23 + i * 0.08 && q > 0.02 ? <g key={r} transform={`translate(${246 + i * 196} ${Y - 90}) scale(${(0.96 * q).toFixed(4)})`}><Red r={r} /></g> : null; })}
      <text x={120} y={Y + 62} fontFamily="Poppins3D" fontWeight={700} fontSize={50} fill="#F3EDE0">{usuario}</text>
      <g transform={`translate(822 ${Y + 44}) scale(${(1 - 0.09 * baja).toFixed(4)})`}>
        {p > 0 && p < 1 && <rect x={-144 - 34 * p} y={-43 - 34 * p} width={288 + 68 * p} height={86 + 68 * p} rx={43 + 34 * p} fill="none" stroke="#FFD140" strokeWidth={4} opacity={1 - p} />}
        <rect x={-144} y={-43} width={288} height={86} rx={43} fill="#FFD140" fillOpacity={1 - 0.8 * on} stroke="#FFD140" strokeWidth={4} />
        <text y={15} textAnchor="middle" fontFamily="Poppins3D" fontWeight={700} fontSize={42} fill="#140E04" opacity={1 - on}>SEGUIR</text>
        <text y={13} textAnchor="middle" fontFamily="Poppins3D" fontWeight={700} fontSize={36} fill="#FFE69E" opacity={on}>SIGUIENDO</text>
      </g>
    </g>
  );
};

// ── Transiciones (24 dic 2026): el último cuadro de la toma anterior se queda encima y se va. circulo = iris que se abre desde (x,y) · barrido = empuje con desenfoque · zoom = la cámara atraviesa el punto · disuelve
type Tr = { t: number; tipo: string; x: number; y: number; dir: number };
const DUR: Record<string, number> = { circulo: 0.5, barrido: 0.34, zoom: 0.36, disuelve: 0.4 };
// Cuadro donde corta el dibujo (igual que round() de Python en tomas.py). Con el tiempo sin redondear, la toma nueva asomaba un cuadro antes de la transición (24 dic 2026).
const cuadroDe = (s: number) => { const x = s * 30, f = Math.floor(x), r = x - f; return Math.abs(r - 0.5) < 1e-6 ? (f % 2 ? f + 1 : f) : Math.round(x); };
const Capas: React.FC<{ t: number; src: string; T: Tr[] }> = ({ t, src, T }) => {
  const V = <OffthreadVideo src={src} muted style={{ width: 1080, height: 1920 }} />;
  const tr = T.map((q) => ({ ...q, t: cuadroDe(q.t) / 30 })).find((q) => t >= q.t - 0.001 && t < q.t + (DUR[q.tipo] || 0.4));
  if (!tr) return <AbsoluteFill>{V}</AbsoluteFill>;
  const u = cl((t - tr.t) / (DUR[tr.tipo] || 0.4));
  const vieja = <Freeze frame={Math.max(0, Math.round(tr.t * 30) - 1)}><OffthreadVideo src={src} muted style={{ width: 1080, height: 1920 }} /></Freeze>;
  const o = `${tr.x}px ${tr.y}px`;
  if (tr.tipo === "circulo") {
    const r = 2250 * u * u * (1.6 - 0.6 * u) + 6;
    const m = `radial-gradient(circle at ${o}, transparent ${r.toFixed(1)}px, #000 ${(r + 2).toFixed(1)}px)`;
    return <AbsoluteFill><AbsoluteFill style={{ transform: `scale(${(1.12 - 0.12 * su(u)).toFixed(4)})`, transformOrigin: o }}>{V}</AbsoluteFill><AbsoluteFill style={{ WebkitMaskImage: m, maskImage: m } as any}>{vieja}</AbsoluteFill>
      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}><circle cx={tr.x} cy={tr.y} r={r} fill="none" stroke="#FFD9A0" strokeWidth={16 * (1 - u) + 1} opacity={1 - u} /></svg></AbsoluteFill>;
  }
  if (tr.tipo === "barrido") {
    const e = su(u); const b = `blur(${(26 * Math.sin(Math.PI * u)).toFixed(1)}px)`; const s = 1 + 0.05 * Math.sin(Math.PI * u);
    return <AbsoluteFill><AbsoluteFill style={{ transform: `translateX(${(-1080 * e * tr.dir).toFixed(1)}px) scale(${s})`, filter: b }}>{vieja}</AbsoluteFill><AbsoluteFill style={{ transform: `translateX(${(1080 * (1 - e) * tr.dir).toFixed(1)}px) scale(${s})`, filter: b }}>{V}</AbsoluteFill></AbsoluteFill>;
  }
  if (tr.tipo === "zoom") {
    const e = u * u;
    return <AbsoluteFill><AbsoluteFill style={{ transform: `scale(${(0.86 + 0.14 * su(u)).toFixed(4)})`, transformOrigin: o }}>{V}</AbsoluteFill><AbsoluteFill style={{ transform: `scale(${(1 + 3.4 * e).toFixed(4)})`, transformOrigin: o, opacity: 1 - su((u - 0.35) / 0.65), filter: `blur(${(9 * e).toFixed(1)}px)` }}>{vieja}</AbsoluteFill></AbsoluteFill>;
  }
  return <AbsoluteFill>{V}<AbsoluteFill style={{ opacity: 1 - su(u) }}>{vieja}</AbsoluteFill></AbsoluteFill>;
};

const lineas = (s: string, max: number) => { const L: string[] = []; for (const w of s.split(" ")) { if (L.length && (L[L.length - 1] + " " + w).length <= max) L[L.length - 1] += " " + w; else L.push(w); } return L; };
const norma = (s: string) => s.toUpperCase().replace(/[^A-Z0-9ÁÉÍÓÚÑÜ]/g, "");
// Título grande sobre la escena oscurecida (los subtítulos callan mientras está)
const Titulo: React.FC<{ s: number; d: number; texto: string; resalta: string }> = ({ s, d, texto, resalta }) => {
  const L = lineas(texto.toUpperCase(), texto.length > 22 ? 13 : 11); const f = Math.min(190, 900 / (Math.max(...L.map((l) => l.length)) * 0.47)); const R = resalta.split(" ").map(norma);
  const k = su(s / 0.14) * (1 - su((s - d + 0.12) / 0.12)); const z = 1.14 - 0.14 * su(s / 0.2) + 0.012 * s;
  return <AbsoluteFill><AbsoluteFill style={{ background: "#05040A", opacity: 0.66 * k }} /><svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}><g transform={`translate(540 ${880 - ((L.length - 1) * f * 1.1) / 2}) scale(${z.toFixed(4)})`} opacity={k} fontFamily="Anton3D" fontSize={f} textAnchor="middle">
    {L.map((l, i) => <text key={i} y={i * f * 1.14 + f * 0.36} fill="#F6F1E7">{l.split(" ").map((w, j) => <tspan key={j} fill={R.includes(norma(w)) ? "#FFC94D" : "#F6F1E7"}>{(j ? " " : "") + w}</tspan>)}</text>)}</g></svg></AbsoluteFill>;
};

const usaFuentes = () => {
  const [h] = React.useState(() => delayRender("fuentes"));
  const [lista, setLista] = React.useState(false);
  React.useEffect(() => { Promise.all([["Poppins3D", "Poppins-Bold.ttf", "700"], ["Anton3D", "Anton-Regular.ttf", "400"]].map(([n, a, w]) => new FontFace(n, `url(${staticFile("fonts/" + a)})`, { weight: w }).load().then((f) => { (document as any).fonts.add(f); }))).then(() => setLista(true)).catch(() => setLista(true)); }, []);
  React.useEffect(() => { if (lista) continueRender(h); }, [lista, h]);
  return lista;
};

const Portada3D: React.FC<{ foto: string; texto: string; resalta: string; abajo: boolean }> = ({ foto, texto, resalta, abajo }) => {
  const lista = usaFuentes(); const L = lineas(texto, texto.length > 20 ? 13 : 10); const f = Math.min(200, 880 / (Math.max(...L.map((l) => l.length)) * 0.47)); const R = resalta.split(" ").map(norma);
  const al = L.length * f * 1.12; const y0 = abajo ? 1560 - al : 330;
  return <AbsoluteFill style={{ background: "#000" }}>{foto && <Img src={staticFile(foto)} style={{ width: 1080, height: 1920, objectFit: "cover" }} />}
    <AbsoluteFill style={{ background: abajo ? "linear-gradient(0deg, rgba(5,4,10,.86) 10%, rgba(5,4,10,0) 52%)" : "linear-gradient(180deg, rgba(5,4,10,.86) 8%, rgba(5,4,10,0) 50%)" }} />
    {lista && <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }} fontFamily="Anton3D" fontSize={f} textAnchor="middle">{L.map((l, i) => <text key={i} x={540} y={y0 + (i + 0.86) * f * 1.12} stroke="#05040A" strokeWidth={14} strokeLinejoin="round" style={{ paintOrder: "stroke" }}>{l.split(" ").map((w, j) => <tspan key={j} fill={R.includes(norma(w)) ? "#FFC94D" : "#F6F1E7"}>{(j ? " " : "") + w}</tspan>)}</text>)}</svg>}
  </AbsoluteFill>;
};

const Video3D: React.FC<{ plan: any }> = ({ plan }) => {
  const t = useCurrentFrame() / 30;
  const lista = usaFuentes();      // los subtítulos se miden cuando la letra ya cargó
  const G = React.useMemo(() => grupos(plan.palabras), [plan]);
  const m = plan.montaje || {};
  const calla = (m.sin_subtitulos || []).some(([a, b]: number[]) => t >= a && t < b);
  const tit = (m.titulos || []).find((q: any) => t >= q.t0 && t < q.t1);
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <PausaRapida t={t} p={plan.pausa}><Capas t={t} src={staticFile(plan.base)} T={m.transiciones || []} /></PausaRapida>
      {tit && lista && <Titulo s={t - tit.t0} d={tit.t1 - tit.t0} texto={String(tit.texto || "")} resalta={String(tit.resalta || "")} />}
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
        {m.cierre && <Cierre t={t} a={m.cierre.t0} sigue={m.cierre.sigue} usuario={m.usuario || "@trendversotv"} />}
        {lista && !calla && !tit && <Subs t={t} G={G} y={m.cierre && t >= m.cierre.t0 - 0.05 ? 1165 : 1400} />}
      </svg>
      <Audio src={staticFile(plan.audio)} />
    </AbsoluteFill>
  );
};
registerRoot(() => (<>
  <Composition id="Portada3D" component={Portada3D as any} width={1080} height={1920} fps={30} durationInFrames={1} defaultProps={{ foto: "", texto: "TRENDVERSO", resalta: "", abajo: false } as any} />
  <Composition id="Video3D" component={Video3D as any} width={1080} height={1920} fps={30} durationInFrames={300} defaultProps={{ planFile: "plan.json" } as any}
    calculateMetadata={async ({ props }: any) => { const plan = await fetch(staticFile(props.planFile)).then((r) => r.json()); return { durationInFrames: Math.ceil(plan.duracion * 30), props: { ...props, plan } }; }} />
</>));
