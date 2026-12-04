// Fondos y objetos en el mismo lenguaje plano (sin contornos), con parallax suave.
import React from "react";
import { W, H, MARCA, tono, rnd } from "./estilo";
import { TextoAjustado } from "./Texto";

export type TipoFondo = "espacio" | "escenario" | "ciudad" | "estudio" | "formas" | "cine" | "alerta" | "cuarto" | "set" | "noticias" | "sala_cine" | "gamer";

export const Fondo: React.FC<{ tipo: TipoFondo; t: number; color?: string; color2?: string; semilla?: number; carteles?: string[]; encuadre?: number }> = ({ tipo, t, color, color2, semilla = 3, carteles, encuadre }) => {

  const R = rnd(semilla);
  const id = `g${tipo}${semilla}`;
  const c1 = color || ({ espacio: MARCA.noche, escenario: "#2a1458", ciudad: "#3b82f6", estudio: "#fde68a", formas: "#8b5cf6", cine: "#7f1d1d", alerta: "#b91c1c", set: "#3b2a5c", cuarto: "#e8923a", noticias: "#0b3d91", sala_cine: "#2b0a0a", gamer: "#1b1036" } as any)[tipo] || "#3b2a5c";
  const c2 = color2 || tono(c1, tipo === "estudio" ? 0.9 : 1.45);
  const grad = (
    <defs>
      <linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={c1} /><stop offset="1" stopColor={c2} /></linearGradient>
    </defs>
  );
  const drift = t * 6;
  if (tipo === "espacio") {
    const est = Array.from({ length: 110 }, (_, i) => {
      const x = R() * W, y = R() * H, r = 1 + R() * 3, f = R() * 6;
      return <circle key={i} cx={(x + drift * (r / 3)) % W} cy={y} r={r} fill="#fff" opacity={0.35 + 0.5 * Math.abs(Math.sin(t * 1.5 + f))} />;
    });
    return (
      <g>{grad}<rect width={W} height={H} fill={`url(#${id})`} />{est}
        <ellipse cx={540} cy={1880} rx={760} ry={160} fill={tono(c1, 1.25)} />
      </g>
    );
  }
  if (tipo === "escenario" || tipo === "cine") {
    const conos = [180, 540, 900].map((x, i) => {
      const a = Math.sin(t * 0.9 + i * 2) * 60;
      return <path key={i} d={`M${x} -40 L${x + a - 260} 1500 L${x + a + 260} 1500z`} fill="#fff7cc" opacity={0.12} />;
    });
    return (
      <g>{grad}<rect width={W} height={H} fill={`url(#${id})`} />
        {tipo === "cine" && Array.from({ length: 9 }, (_, i) => <rect key={i} x={i * 130 - 20} y={0} width={70} height={1500} fill={tono(c1, 0.85)} />)}
        {conos}
        <rect x={0} y={1460} width={W} height={460} fill={tono(c1, 0.6)} />
        <rect x={0} y={1460} width={W} height={26} fill={tono(c1, 1.5)} />
      </g>
    );
  }
  if (tipo === "ciudad") {
    const edif = Array.from({ length: 12 }, (_, i) => {
      const w = 90 + R() * 80, h = 400 + R() * 600, x = i * 95 - 40 - (drift * 0.5) % 95;
      const col = tono("#1e3a8a", 0.8 + R() * 0.4);
      const ven = [];
      for (let yy = 1500 - h + 40; yy < 1440; yy += 60) for (let xx = 18; xx < w - 24; xx += 34) if (R() > 0.35) ven.push(<rect key={`${yy}-${xx}`} x={x + xx} y={yy} width={16} height={26} rx={3} fill="#fde68a" opacity={0.8} />);
      return <g key={i}><rect x={x} y={1500 - h} width={w} height={h} fill={col} />{ven}</g>;
    });
    return (
      <g>{grad}<rect width={W} height={H} fill={`url(#${id})`} />
        <circle cx={820} cy={330} r={110} fill="#fde68a" opacity={0.9} />
        {edif}<rect x={0} y={1500} width={W} height={420} fill="#1f2937" /><rect x={0} y={1500} width={W} height={20} fill="#374151" />
      </g>
    );
  }
  if (tipo === "estudio") {
    return (
      <g>{grad}<rect width={W} height={H} fill={`url(#${id})`} />
        <circle cx={160 + Math.sin(t * 0.5) * 20} cy={360} r={200} fill="#fff" opacity={0.25} />
        <circle cx={940} cy={900 + Math.sin(t * 0.4) * 20} r={260} fill="#fff" opacity={0.18} />
        <rect x={0} y={1480} width={W} height={440} fill={tono(c1, 0.75)} />
      </g>
    );
  }
  if (tipo === "set") return <SetTrendverso t={t} />;
  if (tipo === "noticias") return <SetNoticias t={t} />;
  if (tipo === "sala_cine") return <SalaCine t={t} />;
  if (tipo === "gamer") return <SetGamer t={t} />;
  if (tipo === "cuarto") return <Cuarto t={t} color={color} carteles={carteles} />;
  // formas / alerta
  const blobs = Array.from({ length: 6 }, (_, i) => {
    const x = R() * W, y = R() * H, r = 120 + R() * 220;
    return <circle key={i} cx={x + Math.sin(t * 0.6 + i) * 30} cy={y + Math.cos(t * 0.5 + i) * 30} r={r} fill="#fff" opacity={0.08 + R() * 0.08} />;
  });
  const rayos = tipo === "alerta" ? Array.from({ length: 16 }, (_, i) => {
    const a = (i / 16) * Math.PI * 2 + t * 0.2;
    return <path key={i} d={`M540 820 L${540 + 1800 * Math.cos(a)} ${820 + 1800 * Math.sin(a)} L${540 + 1800 * Math.cos(a + 0.12)} ${820 + 1800 * Math.sin(a + 0.12)}z`} fill="#000" opacity={0.12} />;
  }) : null;
  return <g>{grad}<rect width={W} height={H} fill={`url(#${id})`} />{rayos}{blobs}</g>;
};

const pop = (t: number, at: number) => {
  const k = Math.min(1, Math.max(0, (t - at) / 0.45));
  if (k <= 0) return 0;
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(k - 1, 3) + c1 * Math.pow(k - 1, 2);
};

export type TipoObjeto = "planeta" | "calendario" | "claqueta" | "estrella" | "flecha" | "numero" | "linea_tiempo" | "rayo" | "corazon" | "signo";

export const Objeto: React.FC<{ tipo: TipoObjeto; t: number; at?: number; x: number; y: number; escala?: number; color?: string; texto?: string; datos?: any }> = ({ tipo, t, at = 0, x, y, escala = 1, color, texto, datos = {} }) => {
  const s = pop(t, at) * escala;
  if (s <= 0.001) return null;
  const fl = Math.sin((t - at) * 1.8) * 6;
  let el: React.ReactNode = null;
  if (tipo === "planeta") {
    const c = color || MARCA.naranja;
    el = <g><circle r={130} fill={c} /><path d="M-130 0 a130 130 0 0 0 260 0 a130 44 0 0 1 -260 0z" fill={tono(c, 0.85)} />
      <ellipse rx={210} ry={40} fill="none" stroke="#fde68a" strokeWidth={14} transform={`rotate(${-14 + Math.sin(t) * 3})`} /></g>;
  } else if (tipo === "calendario") {
    const dia = datos.dia || 18;
    const c = color || MARCA.rojo;
    const brillo = 0.5 + 0.5 * Math.abs(Math.sin((t - at) * 4));
    const celdas = [];
    for (let i = 0; i < 31; i++) {
      const cx = -245 + (i % 7) * 82, cy = -40 + Math.floor(i / 7) * 74;
      const hoy = i + 1 === dia;
      celdas.push(<g key={i}><rect x={cx - 32} y={cy - 28} width={64} height={56} rx={12} fill={hoy ? c : "#f3f4f6"} opacity={hoy ? 0.75 + 0.25 * brillo : 1} />
        <text x={cx} y={cy + 2} textAnchor="middle" dominantBaseline="middle" fontFamily="Poppins" fontWeight="700" fontSize={hoy ? 34 : 26} fill={hoy ? "#fff" : "#374151"}>{i + 1}</text></g>);
    }
    el = <g><rect x={-310} y={-210} width={620} height={560} rx={36} fill="#fff" /><rect x={-310} y={-210} width={620} height={120} rx={36} fill={c} /><rect x={-310} y={-130} width={620} height={40} fill={c} />
      <TextoAjustado texto={datos.mes || "DICIEMBRE 2026"} x={0} y={-150} maxAncho={540} maxPx={54} maxLineas={1} />
      {celdas}</g>;
  } else if (tipo === "claqueta") {
    const ab = Math.max(0, Math.sin((t - at) * 3)) * 18;
    el = <g><rect x={-200} y={-60} width={400} height={240} rx={18} fill="#1f2937" />
      <g transform={`rotate(${-ab} -200 -60)`}><rect x={-200} y={-130} width={400} height={70} rx={10} fill="#111827" />
        {[0, 1, 2, 3, 4].map((i) => <path key={i} d={`M${-180 + i * 80} -130 l40 0 l-30 70 l-40 0z`} fill="#fff" />)}</g>
      {texto && <TextoAjustado texto={texto} x={0} y={60} maxAncho={340} maxPx={52} maxLineas={2} />}</g>;
  } else if (tipo === "estrella") {
    const c = color || MARCA.amarillo;
    const pts = Array.from({ length: 10 }, (_, i) => { const r = i % 2 ? 50 : 120, a = (i / 10) * Math.PI * 2 - Math.PI / 2; return `${r * Math.cos(a)},${r * Math.sin(a)}`; }).join(" ");
    el = <g transform={`rotate(${(t - at) * 20})`}><polygon points={pts} fill={c} /></g>;
  } else if (tipo === "flecha") {
    const c = color || MARCA.amarillo;
    const b = Math.sin((t - at) * 6) * 14;
    el = <g transform={`translate(${b} 0)`}><path d="M-120 -28 L40 -28 L40 -70 L130 0 L40 70 L40 28 L-120 28z" fill={c} /></g>;
  } else if (tipo === "numero") {
    const c = color || MARCA.amarillo;
    el = <g><circle r={150} fill={c} /><TextoAjustado texto={texto || "1"} x={0} y={8} maxAncho={230} maxPx={150} maxLineas={1} color="#1b1446" /></g>;
  } else if (tipo === "linea_tiempo") {
    const ps: { label: string }[] = datos.puntos || [{ label: "2022" }, { label: "2024" }];
    const k = Math.min(1, Math.max(0, (t - at) / 1.2));
    el = <g><rect x={-400} y={-8} width={800} height={16} rx={8} fill="#ffffff" opacity={0.35} /><rect x={-400} y={-8} width={800 * k} height={16} rx={8} fill={color || MARCA.amarillo} />
      {ps.map((p, i) => { const px = -400 + (800 * i) / Math.max(1, ps.length - 1); const on = k >= i / Math.max(1, ps.length - 1);
        return <g key={i}><circle cx={px} cy={0} r={on ? 34 : 24} fill={on ? (color || MARCA.amarillo) : "#ffffff55"} /><TextoAjustado texto={p.label} x={px} y={80} maxAncho={240} maxPx={46} maxLineas={1} /></g>; })}</g>;
  } else if (tipo === "rayo") {
    el = <g><path d="M30 -170 L-80 20 L0 20 L-40 170 L90 -30 L10 -30 L60 -170z" fill={color || MARCA.amarillo} /></g>;
  } else if (tipo === "corazon") {
    const b = 1 + Math.abs(Math.sin((t - at) * 5)) * 0.08;
    el = <g transform={`scale(${b})`}><path d="M0 120 C-170 0 -120 -140 0 -60 C120 -140 170 0 0 120z" fill={color || MARCA.rojo} /></g>;
  } else if (tipo === "signo") {
    el = <g><circle r={120} fill={color || MARCA.morado} /><TextoAjustado texto={texto || "?"} x={0} y={8} maxAncho={180} maxPx={170} maxLineas={1} /></g>;
  }
  return <g transform={`translate(${x} ${y + fl}) scale(${s})`}>{el}</g>;
};

// Cuarto detallado con contorno: pared en esquina, ventana con persianas y haz de luz, repisas con objetos,
// carteles con chistes, piso de madera. Estilo cartoon de TV (contorno oscuro, sombras duras).
const T = "#1d1220";
export const Cuarto: React.FC<{ t: number; color?: string; carteles?: string[] }> = ({ t, color = "#e8923a", carteles = ["SE VIENE DOOMSDAY", "EL SPOILER ES UN ESTADO MENTAL"] }) => {
  const pared = color, paredS = tono(color, 0.78), techo = tono(color, 0.55), piso = "#6b2f1f", pisoS = "#552416";
  const brillo = 0.82 + 0.06 * Math.sin(t * 0.8);
  const sw = { stroke: T, strokeWidth: 5, strokeLinejoin: "round" as const };
  return (
    <g>
      <rect width={W} height={H} fill={pared} />
      <path d={`M0 0 L${W} 0 L${W} 300 L560 420 L0 300z`} fill={techo} {...sw} />
      <path d={`M560 420 L${W} 300 L${W} 1500 L560 1420z`} fill={paredS} {...sw} />
      <path d={`M0 300 L560 420 L560 1420 L0 1500z`} fill={pared} {...sw} />
      <path d={`M0 330 L560 450 L${W} 330`} stroke={tono(pared, 0.65)} strokeWidth={18} fill="none" />
      {/* lámpara de techo */}
      <g {...sw}><path d="M520 40 L520 160" fill="none" /><path d="M470 160 Q520 120 570 160 L590 200 L450 200z" fill="#d9a25a" /><ellipse cx={520} cy={205} rx={40} ry={14} fill="#fff3c4" /></g>
      {/* ventana con persianas (pared derecha) */}
      <g {...sw}>
        <path d="M680 520 L1010 470 L1010 1080 L680 1080z" fill="#ffe9a8" />
        {Array.from({ length: 16 }, (_, i) => <path key={i} d={`M680 ${540 + i * 34} L1010 ${492 + i * 36}`} fill="none" strokeWidth={4} />)}
        <path d="M680 520 L1010 470 L1010 1080 L680 1080z" fill="none" strokeWidth={10} />
      </g>
      {/* haz de luz entrando */}
      <path d="M680 540 L1010 490 L620 1500 L140 1500z" fill="#fff3a0" opacity={0.28 * brillo} />
      {/* repisas con objetos (pared izquierda) */}
      <g {...sw}>
        <path d="M30 560 L400 600 L400 625 L30 585z" fill="#7a3b22" />
        <path d="M30 820 L400 860 L400 885 L30 845z" fill="#7a3b22" />
        {[60, 130, 200, 270, 340].map((x, i) => {
          const c = ["#e84855", "#4ea8de", "#f4d35e", "#90be6d", "#c77dff"][i];
          return <g key={x}><rect x={x} y={470 + i * 8} width={46} height={96} rx={10} fill={c} /><rect x={x + 12} y={452 + i * 8} width={22} height={22} rx={4} fill="#eee" /></g>;
        })}
        {[60, 150, 250].map((x, i) => <rect key={x} x={x} y={730 + i * 10} width={70} height={95} rx={6} fill={["#ffffff", "#8ecae6", "#ffb703"][i]} />)}
        <circle cx={340} cy={790} r={42} fill="#fefae0" /><path d="M340 790 L340 762 M340 790 L362 800" fill="none" />
      </g>
      {/* carteles con chiste */}
      <g {...sw}>
        <rect x={150} y={990} width={300} height={190} rx={6} fill="#fff7d6" transform="rotate(-3 300 1085)" />
        <rect x={720} y={1120} width={240} height={160} rx={6} fill="#fff7d6" transform="rotate(4 840 1200)" />
      </g>
      <TextoAjustado texto={carteles[0] || ""} x={300} y={1085} maxAncho={260} maxPx={44} maxLineas={3} color={T} />
      <TextoAjustado texto={carteles[1] || ""} x={840} y={1200} maxAncho={200} maxPx={34} maxLineas={4} color={T} />
      {/* piso de madera */}
      <path d={`M0 1500 L560 1420 L${W} 1500 L${W} ${H} L0 ${H}z`} fill={piso} {...sw} />
      {Array.from({ length: 9 }, (_, i) => <path key={i} d={`M${560 + (i - 4) * 40} 1420 L${560 + (i - 4) * 300} ${H}`} stroke={pisoS} strokeWidth={6} />)}
      <path d="M140 1500 L620 1500 L700 1920 L-200 1920z" fill="#fff3a0" opacity={0.18 * brillo} />
      {/* alfombra */}
      <ellipse cx={540} cy={1640} rx={420} ry={110} fill="#c1121f" {...sw} />
      <ellipse cx={540} cy={1640} rx={330} ry={80} fill="none" stroke="#ffb703" strokeWidth={8} />
    </g>
  );
};

// SET PRINCIPAL de Trendverso: estudio con letrero de neón, librero, sofá, cuadros con frases, ventana con luz,
// lámpara, planta, mesita y piso de madera. Contorno de tinta y sombras duras (mismo lenguaje que los personajes).
export const SetTrendverso: React.FC<{ t: number }> = ({ t }) => {
  const sw = { stroke: T, strokeWidth: 5, strokeLinejoin: "round" as const };
  const parpadeoNeon = 0.85 + 0.15 * Math.abs(Math.sin(t * 9)) * (Math.sin(t * 0.7) > 0.96 ? 0.2 : 1);
  const libros = [];
  const R = rnd(5);
  for (let fila = 0; fila < 4; fila++) {
    let x = 62;
    while (x < 270) {
      const w = 18 + R() * 16, h = 100 + R() * 40;
      const c = ["#e63946", "#457b9d", "#f4a261", "#2a9d8f", "#8338ec", "#ffbe0b", "#3a86ff", "#fb5607"][Math.floor(R() * 8)];
      if (R() > 0.85 && x < 220) { libros.push(<circle key={`${fila}-${x}`} cx={x + 22} cy={560 + fila * 190 + 22} r={26} fill="#8b5cf6" {...sw} />); x += 52; continue; }
      libros.push(<rect key={`${fila}-${x}`} x={x} y={600 + fila * 190 - h + 2 * 20} width={w} height={h - 20} rx={3} fill={c} {...sw} strokeWidth={4} />);
      x += w + 3;
    }
  }
  return (
    <g>
      <defs>
        <filter id="neon" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="9" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        <linearGradient id="paredSet" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#3b2a5c" /><stop offset="1" stopColor="#523a7a" /></linearGradient>
        <pattern id="papel" width="60" height="60" patternUnits="userSpaceOnUse"><path d="M30 8 l4 8 9 1 -7 6 2 9 -8 -5 -8 5 2 -9 -7 -6 9 -1z" fill="#ffffff" opacity="0.05" /></pattern>
      </defs>
      {/* pared con papel tapiz y zócalo de madera */}
      <rect width={W} height={1380} fill="url(#paredSet)" />
      <rect width={W} height={1380} fill="url(#papel)" />
      <rect x={0} y={1180} width={W} height={200} fill="#7a4a2a" {...sw} />
      {Array.from({ length: 8 }, (_, i) => <rect key={i} x={20 + i * 135} y={1205} width={110} height={150} rx={6} fill="none" stroke="#5c3520" strokeWidth={6} />)}
      {/* letrero de neón */}
      <rect x={170} y={90} width={740} height={210} rx={30} fill="#1a1230" {...sw} />
      <g filter="url(#neon)" opacity={parpadeoNeon}>
        <text x={540} y={205} textAnchor="middle" fontFamily="Poppins" fontWeight="700" fontSize={104} fill="none" stroke="#ff4fd8" strokeWidth={7}>TRENDVERSO</text>
        <text x={540} y={272} textAnchor="middle" fontFamily="Poppins" fontWeight="700" fontSize={52} fill="none" stroke="#4cc9f0" strokeWidth={5} letterSpacing="18">T V</text>
      </g>
      <g transform="translate(860 255)" filter="url(#neon)" opacity={parpadeoNeon}>
        <circle r={22} fill="none" stroke="#a78bfa" strokeWidth={6} /><ellipse rx={38} ry={10} fill="none" stroke="#fbbf24" strokeWidth={5} transform="rotate(-20)" />
      </g>
      {/* librero */}
      <g>
        <rect x={40} y={420} width={250} height={800} fill="#6b3d22" {...sw} />
        <rect x={52} y={432} width={226} height={776} fill="#3d2414" />
        {[0, 1, 2, 3].map((f) => <rect key={f} x={52} y={600 + f * 190} width={226} height={18} fill="#7d4a2a" {...sw} strokeWidth={4} />)}
        {libros}
        <path d="M200 440 q20 -40 40 0 q-20 10 -40 0z" fill="#2a9d8f" {...sw} />
        <rect x={208} y={440} width={24} height={30} fill="#c1440e" {...sw} />
      </g>
      {/* ventana con persianas y luz */}
      <g {...sw}>
        <rect x={770} y={420} width={260} height={560} fill="#ffe9a8" />
        {Array.from({ length: 15 }, (_, i) => <path key={i} d={`M770 ${450 + i * 36} L1030 ${450 + i * 36}`} strokeWidth={4} />)}
        <rect x={770} y={420} width={260} height={560} fill="none" strokeWidth={12} />
        <rect x={750} y={970} width={300} height={26} fill="#f5ebe0" />
      </g>
      <path d="M770 450 L1030 450 L760 1920 L120 1920z" fill="#fff3a0" opacity={0.16} />
      {/* cuadros con frases */}
      <g {...sw}>
        <rect x={340} y={420} width={190} height={250} fill="#f1c40f" transform="rotate(-2 435 545)" />
        <rect x={560} y={440} width={180} height={230} fill="#fefae0" transform="rotate(2 650 555)" />
        <rect x={360} y={720} width={360} height={120} fill="#ef476f" />
      </g>
      <TextoAjustado texto="LO QUE ES TENDENCIA, AQUÍ SE EXPLICA" x={435} y={545} maxAncho={160} maxPx={34} maxLineas={6} minPx={20} color="#1d1220" />
      <TextoAjustado texto="DATOS REALES. HISTORIAS QUE ENGANCHAN." x={650} y={555} maxAncho={150} maxPx={30} maxLineas={6} minPx={18} color="#1d1220" />
      <TextoAjustado texto="SÍGUENOS @TRENDVERSOTV" x={540} y={780} maxAncho={320} maxPx={40} maxLineas={2} color="#ffffff" />
      {/* nota adhesiva */}
      <g transform="rotate(6 690 920)" {...sw}><rect x={630} y={870} width={130} height={110} fill="#ffd166" /></g>
      <TextoAjustado texto="SIN SPOILERS* *casi" x={695} y={925} maxAncho={110} maxPx={26} maxLineas={4} minPx={16} color="#1d1220" />
      {/* lámpara de pie */}
      <g {...sw}>
        <path d="M330 1360 L330 900" strokeWidth={10} fill="none" />
        <path d="M285 900 L375 900 L355 830 L305 830z" fill="#f4a261" />
        <ellipse cx={330} cy={1365} rx={45} ry={12} fill="#2b2d42" />
      </g>
      <ellipse cx={330} cy={905} rx={60} ry={18} fill="#fff3a0" opacity={0.5} />
      {/* sofá */}
      <g {...sw}>
        <rect x={360} y={1040} width={420} height={190} rx={40} fill="#e76f51" />
        <rect x={340} y={1150} width={460} height={150} rx={30} fill="#d1495b" />
        <rect x={320} y={1100} width={70} height={210} rx={30} fill="#c0394b" />
        <rect x={750} y={1100} width={70} height={210} rx={30} fill="#c0394b" />
        <rect x={420} y={1090} width={120} height={90} rx={24} fill="#ffd166" transform="rotate(-8 480 1135)" />
        <rect x={600} y={1090} width={120} height={90} rx={24} fill="#06d6a0" transform="rotate(7 660 1135)" />
        <rect x={360} y={1300} width={22} height={40} fill="#3d2414" /><rect x={760} y={1300} width={22} height={40} fill="#3d2414" />
      </g>
      {/* planta */}
      <g {...sw}>
        {[-50, -20, 10, 35, -70, 55].map((a, i) => <path key={i} d={`M930 1250 Q${930 + a * 1.6} ${1080 - i * 12} ${930 + a * 2.4} ${1010 - (i % 3) * 30} Q${930 + a} ${1120} 930 1250z`} fill={i % 2 ? "#2a9d8f" : "#52b788"} transform={`rotate(${Math.sin(t * 1.3 + i) * 2} 930 1250)`} />)}
        <path d="M880 1240 L980 1240 L965 1360 L895 1360z" fill="#bc6c25" />
      </g>
      {/* piso */}
      <rect x={0} y={1380} width={W} height={540} fill="#8a5a3b" {...sw} />
      {Array.from({ length: 12 }, (_, i) => <path key={i} d={`M${-200 + i * 130} 1380 L${-600 + i * 200} 1920`} stroke="#6f4528" strokeWidth={6} />)}
      {Array.from({ length: 4 }, (_, i) => <path key={"h" + i} d={`M0 ${1450 + i * 120} L${W} ${1450 + i * 120}`} stroke="#6f4528" strokeWidth={4} opacity={0.6} />)}
      <ellipse cx={540} cy={1640} rx={470} ry={130} fill="#264653" {...sw} />
      <ellipse cx={540} cy={1640} rx={380} ry={95} fill="none" stroke="#e9c46a" strokeWidth={8} />
      <path d="M120 1380 L780 1380 L1000 1920 L-200 1920z" fill="#fff3a0" opacity={0.1} />
    </g>
  );
};

// Escritorio de noticias: pantallas, ticker de última hora, mesa con logo.
export const SetNoticias: React.FC<{ t: number }> = ({ t }) => {
  const sw = { stroke: T, strokeWidth: 5, strokeLinejoin: "round" as const };
  const tick = (t * 160) % 1400;
  return (
    <g>
      <defs><linearGradient id="newsbg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#0b3d91" /><stop offset="1" stopColor="#051a3d" /></linearGradient></defs>
      <rect width={W} height={H} fill="url(#newsbg)" />
      {Array.from({ length: 12 }, (_, i) => <rect key={i} x={i * 95} y={0} width={4} height={1400} fill="#ffffff" opacity={0.05} />)}
      <g {...sw}>
        <rect x={90} y={360} width={420} height={260} rx={16} fill="#111827" /><rect x={110} y={380} width={380} height={220} rx={8} fill="#1d4ed8" />
        <rect x={570} y={360} width={420} height={260} rx={16} fill="#111827" /><rect x={590} y={380} width={380} height={220} rx={8} fill="#be123c" />
      </g>
      <TextoAjustado texto="ÚLTIMA HORA" x={300} y={490} maxAncho={340} maxPx={60} maxLineas={1} />
      <TextoAjustado texto="TRENDVERSO NEWS" x={780} y={490} maxAncho={340} maxPx={52} maxLineas={2} />
      <rect x={0} y={1180} width={W} height={90} fill="#dc2626" {...sw} />
      <rect x={0} y={1180} width={260} height={90} fill="#111827" />
      <text x={130} y={1238} textAnchor="middle" fontFamily="Poppins" fontWeight="700" fontSize={40} fill="#fbbf24">EN VIVO</text>
      <g clipPath="url(#tickclip)"><clipPath id="tickclip"><rect x={260} y={1180} width={W - 260} height={90} /></clipPath>
        <text x={1100 - tick} y={1240} fontFamily="Poppins" fontWeight="700" fontSize={42} fill="#fff">SÍGUENOS @TRENDVERSOTV · LO QUE ES TENDENCIA, AQUÍ SE EXPLICA · </text></g>
      <rect x={0} y={1270} width={W} height={650} fill="#0f172a" />
      <path d="M60 1380 L1020 1380 L1080 1600 L0 1600z" fill="#1e3a8a" {...sw} />
      <rect x={0} y={1600} width={W} height={60} fill="#172554" {...sw} />
      <g transform="translate(540 1490)"><circle r={50} fill="#8b5cf6" {...sw} /><ellipse rx={84} ry={20} fill="none" stroke="#fbbf24" strokeWidth={9} transform="rotate(-18)" /></g>
    </g>
  );
};

// Sala de cine: pantalla brillante, cortinas, butacas en fila.
export const SalaCine: React.FC<{ t: number }> = ({ t }) => {
  const sw = { stroke: T, strokeWidth: 5, strokeLinejoin: "round" as const };
  const luz = 0.75 + 0.25 * Math.sin(t * 3);
  return (
    <g>
      <rect width={W} height={H} fill="#2b0a0a" />
      <path d="M0 0 L200 0 Q160 600 220 1300 L0 1300z" fill="#9b1c1c" {...sw} />
      <path d="M1080 0 L880 0 Q920 600 860 1300 L1080 1300z" fill="#9b1c1c" {...sw} />
      <rect x={210} y={200} width={660} height={420} fill="#e0f2fe" opacity={luz} {...sw} />
      <path d="M210 620 L870 620 L1080 1300 L0 1300z" fill="#bae6fd" opacity={0.12 * luz} />
      <TextoAjustado texto="PRÓXIMAMENTE" x={540} y={410} maxAncho={560} maxPx={80} maxLineas={1} color="#1e293b" />
      {[0, 1, 2].map((f) => Array.from({ length: 8 - f }, (_, i) => {
        const w = 150 + f * 20, x = 40 + f * 30 + i * (w - 10), y = 1350 + f * 190;
        return <g key={`${f}-${i}`} {...sw}><rect x={x} y={y} width={w - 20} height={150} rx={30} fill="#7f1d1d" /><rect x={x + 10} y={y + 100} width={w - 40} height={60} rx={14} fill="#991b1b" /></g>;
      }))}
    </g>
  );
};

// Sofá gamer: TV grande con juego (formas propias), consola, luces LED.
export const SetGamer: React.FC<{ t: number }> = ({ t }) => {
  const sw = { stroke: T, strokeWidth: 5, strokeLinejoin: "round" as const };
  const hue = (t * 40) % 360;
  return (
    <g>
      <rect width={W} height={H} fill="#1b1036" />
      <rect x={0} y={0} width={W} height={14} fill={`hsl(${hue},90%,60%)`} /><rect x={0} y={1366} width={W} height={14} fill={`hsl(${(hue + 120) % 360},90%,60%)`} />
      <g {...sw}><rect x={140} y={300} width={800} height={480} rx={20} fill="#0f0f17" /><rect x={165} y={325} width={750} height={430} rx={8} fill="#0ea5e9" /></g>
      <path d="M165 650 L330 560 L470 640 L650 520 L915 640 L915 755 L165 755z" fill="#22c55e" />
      <circle cx={760} cy={420} r={50} fill="#fde047" />
      <rect x={400 + Math.sin(t * 2) * 120} y={590} width={40} height={60} rx={8} fill="#ef4444" stroke={T} strokeWidth={4} />
      <rect x={420} y={780} width={240} height={40} fill="#111827" {...sw} />
      <g {...sw}><rect x={300} y={980} width={480} height={90} rx={20} fill="#1f2937" /><rect x={340} y={940} width={160} height={50} rx={14} fill="#111827" /><circle cx={680} cy={1025} r={14} fill="#a3e635" /></g>
      <g {...sw}>
        <rect x={180} y={1120} width={720} height={200} rx={50} fill="#4c1d95" /><rect x={150} y={1240} width={780} height={140} rx={40} fill="#5b21b6" />
        <rect x={130} y={1180} width={90} height={220} rx={40} fill="#3b0764" /><rect x={860} y={1180} width={90} height={220} rx={40} fill="#3b0764" />
      </g>
      <rect x={0} y={1380} width={W} height={540} fill="#24124a" {...sw} />
      <ellipse cx={540} cy={1640} rx={470} ry={130} fill="#312e81" {...sw} />
    </g>
  );
};
