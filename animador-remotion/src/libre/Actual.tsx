/*
 * «Steve Rogers lanza rayos dorados: ¿es la Odinforce de Thor?» — estilo hf:film (+ hf:motion), vertical, look de tráiler.
 * Mundo único: un risco bajo la tormenta nocturna (el presente) y un ocaso ámbar (el origen, lo antiguo). Un solo acento:
 * el ORO de la Odinforce, el mismo de las tomas 3D. Protagonista genérico (EL PORTADOR, capa y martillo de guerra genérico),
 * secundarios en silueta (el rey antiguo y sus hermanos) y la mano de un aliado. Nada de diseños de Marvel.
 *
 * MOMENTO FIRMA: (1) el origen — los dos hermanos a contraluz se deshacen en polvo de oro fino que viaja a la mano del rey y
 * forma la esfera; la esfera se transforma (morph) en un reloj cuyas agujas frenan justo en «Detiene el tiempo»;
 * (2) BULLET TIME — se atraviesa el reloj (iris) y todo queda congelado: lluvia suspendida, el rayo quieto en el aire,
 * chispas detenidas, y la cámara gira alrededor del portador (parallax por capas) antes de entrar al rayo y a la galaxia 3D.
 *
 * Cámara: crash zoom (ODINFORCE), rampa de velocidad (el martillo sube lento y se dispara), dutch + tensión (subida tonal),
 * whip pans (montaje tráiler), shake (golpe), seguimiento lateral (el rey), FPV (rayo hacia el rival), dolly in (origen,
 * artículo), grúa (origen y risco final), iris/push-through (reloj), órbita/bullet time, rack focus (artículo en el dip),
 * dolly out (cierre). Transformaciones: martillo → página de cómic, esfera → reloj, anillo de galaxia → martillo,
 * paneles → tarjeta del artículo. Tarjetas de título: EN LOS CÓMICS, DESTRUYE GALAXIAS, NADA ESTÁ CONFIRMADO, ¿DIGNO O TRAMPA?
 * Todo se cuelga de plan.palabras / plan.sonido: si cambia el audio, los cortes se mueven solos.
 */
import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame } from "remotion";
import {
  C,
  Capa,
  Cartel,
  DefsWhip,
  Flash,
  Grano,
  PalabraGolpe,
  Rotulo,
  SP,
  Subtitulos,
  TarjetaTitulo,
  TT,
  agrupar,
  pr,
  tiempos,
  useFuentes,
  whipIn,
  whipOut,
  EO,
} from "./sr_base";
import { E1a, E1b, E2, E2b, E3a, E3b, E3d, E4, E5a, E5b, E5c, E6a, E6b, E7, M1, M2, M3, M4, M5, M6 } from "./sr_escenas";

type Esc = React.FC<SP>;

const Par: React.FC<{ t: number; T: TT; cut: number; A: Esc; B: Esc; dir?: number }> = ({ t, T, cut, A, B, dir = -1 }) => {
  const o = whipOut(t, cut, 0.24, dir);
  const i = whipIn(t, cut, 0.28, dir);
  return (
    <>
      <Capa x={o.x} blurX={o.blur}>
        <A t={t} T={T} />
      </Capa>
      <Capa x={i.x} blurX={i.blur}>
        <B t={t} T={T} />
      </Capa>
    </>
  );
};

function escena(t: number, T: TT): React.ReactNode {
  const P = { t, T };
  const W = 0.28; // duración del barrido
  if (t < T.rayos) return <E1a {...P} />;
  if (t < T.whoosh1) return <E1b {...P} />;
  if (t < T.whoosh1 + W) return <Par {...P} cut={T.whoosh1} A={E1b} B={M1} />;
  if (t < T.golpe1) return <M1 {...P} />;
  if (t < T.swipe1) return <M2 {...P} />;
  if (t < T.swipe1 + W) return <Par {...P} cut={T.swipe1} A={M2} B={M3} dir={1} />;
  if (t < T.whoosh1b) return <M3 {...P} />;
  if (t < T.whoosh1b + W) return <Par {...P} cut={T.whoosh1b} A={M3} B={M4} />;
  if (t < T.swipe1b) return <M4 {...P} />;
  if (t < T.swipe1b + W) return <Par {...P} cut={T.swipe1b} A={M4} B={M5} dir={1} />;
  const m6 = T.stop1 - 0.8;
  if (t < m6) return <M5 {...P} />;
  if (t < T.drop1) {
    // cambio por desenfoque: el panel se disuelve mientras se dibuja el contorno del martillo
    const q = pr(t, m6, 0.2, EO);
    return (
      <>
        <M6 {...P} />
        {q < 1 && (
          <Capa blur={q * 14} op={1 - q}>
            <M5 {...P} />
          </Capa>
        )}
      </>
    );
  }
  const finCard1 = T.odinforce2 - 0.08;
  if (t < finCard1) return <TarjetaTitulo t={t} t0={T.drop1} t1={finCard1} lineas={["EN LOS CÓMICS"]} entrada="punch" />;
  const e2b = T.shimmer2 + 0.5;
  if (t < e2b) return <E2 {...P} />;
  if (t < T.s3) return <E2b {...P} />;
  if (t < T.s3 + 0.32) {
    // iris: se atraviesa el reloj hacia el tiempo detenido
    const q = pr(t, T.s3, 0.32, (x) => x * x * x);
    const r = 300 + q * 1500;
    return (
      <>
        <Capa s={r / 300} ox={540} oy={860}>
          <E2b t={T.s3} T={T} />
        </Capa>
        <AbsoluteFill style={{ clipPath: `circle(${r.toFixed(1)}px at 540px 860px)` }}>
          <E3a {...P} />
        </AbsoluteFill>
      </>
    );
  }
  if (t < T.toma1) return <E3a {...P} />;
  if (t < T.whoosh3) return <E3b {...P} />;
  const card2 = T.whoosh3 + 0.9;
  if (t < T.whoosh3 + W) {
    const o = whipOut(t, T.whoosh3, 0.24, -1);
    const i = whipIn(t, T.whoosh3, 0.28, -1);
    return (
      <>
        <Capa x={o.x} blurX={o.blur}>
          <E3b {...P} />
        </Capa>
        <Capa x={i.x} blurX={i.blur}>
          <TarjetaTitulo t={t} t0={T.whoosh3} t1={card2} lineas={["DESTRUYE", "GALAXIAS"]} entrada="empuje" />
        </Capa>
      </>
    );
  }
  if (t < card2) return <TarjetaTitulo t={t} t0={T.whoosh3} t1={card2} lineas={["DESTRUYE", "GALAXIAS"]} entrada="empuje" />;
  if (t < T.s4) return <E3d {...P} />;
  if (t < T.drop4) return <E4 {...P} />;
  if (t < T.poder5) return <E5a {...P} />;
  const e5c = T.swipe5 + 1.1;
  if (t < e5c) return <E5b {...P} />;
  if (t < T.s6) return <E5c {...P} />;
  if (t < T.nada) return <E6a {...P} />;
  if (t < T.swell6)
    return (
      <TarjetaTitulo t={t} t0={T.nada} t1={T.swell6} lineas={["NADA ESTÁ", "CONFIRMADO"]} fondo="oscuro" entrada="empuje">
        <E6a {...P} />
      </TarjetaTitulo>
    );
  if (t < T.drop6) return <E6b {...P} />;
  const finCard4 = T.cuentame - 0.1;
  if (t < finCard4) return <TarjetaTitulo t={t} t0={T.drop6} t1={finCard4} lineas={["¿DIGNO", "O TRAMPA?"]} entrada="punch" />;
  return <E7 {...P} />;
}

export const Libre: React.FC<{ plan: any }> = ({ plan }) => {
  useFuentes();
  const frame = useCurrentFrame();
  const T = React.useMemo(() => (plan ? tiempos(plan) : null), [plan]);
  const grupos = React.useMemo(() => (plan ? agrupar(plan.palabras || []) : []), [plan]);
  if (!plan || !T) return <AbsoluteFill style={{ background: C.negro }} />;
  const t = frame / 30;

  const enTarjeta =
    (t >= T.drop1 && t < T.odinforce2 - 0.08) || (t >= T.whoosh3 && t < T.s4) || (t >= T.nada && t < T.swell6) || (t >= T.drop6 && t < T.cuentame - 0.1);
  const ocultar = t < T.s2 || enTarjeta;
  let evita: string[] = [];
  if (t >= T.hermanos - 0.05 && t < T.shimmer2) evita = ["odin"];
  if (t >= T.s3 - 0.05 && t < T.toma1) evita = ["detiene"];
  if (t >= T.rayo4 - 0.05 && t < T.rayo4 + 1.15) evita = ["rayo", "dorado"];
  if (t >= T.s5 - 0.05 && t < T.acuerdoFin) evita = ["fans"];
  if (t >= T.thor6 - 0.05 && t < T.nada) evita = ["solo", "presta", "poder"];

  const gancho = String(plan.gancho || plan.lineas?.[0]?.texto || "");
  const twGancho = T.ws.filter((w) => w.t0 < T.fin1 + 0.01).map((w) => w.t0);

  return (
    <AbsoluteFill style={{ background: C.negro }}>
      <DefsWhip />
      {escena(t, T)}
      {/* cartel del gancho: la frase completa y literal, palabra a palabra */}
      <Cartel t={t} t0={0.3} t1={T.whoosh1} texto={gancho} tiempos={twGancho} resalta={[7]} y={1150} maxLineas={3} />
      <Rotulo t={t} t0={0.1} t1={T.rayos} texto="Escena recreada, no es la película" y={236} />
      <PalabraGolpe t={t} t0={T.shimmer2 + 0.05} t1={T.shimmer2 + 1.5} texto="NACE EL PODER" cy={1330} max={140} />
      <Flash t={t} at={[T.rayos + 0.36]} color={C.oro2} k={0.45} />
      <Flash t={t} at={[T.golpe1]} color="#FFF1D0" k={0.75} d={0.2} />
      <Flash t={t} at={[T.shimmer2]} color={C.oro2} k={0.2} d={0.25} />
      <Flash t={t} at={[T.drop4]} color="#FFFFFF" k={0.25} d={0.12} />
      <Subtitulos t={t} grupos={grupos} ocultar={ocultar} evita={evita} y={1530} />
      <Grano frame={frame} />
      <Audio src={staticFile(plan.audio)} />
    </AbsoluteFill>
  );
};
