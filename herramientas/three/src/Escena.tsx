import React, {useEffect, useRef} from 'react';
import {AbsoluteFill, cancelRender, continueRender, delayRender, staticFile, useCurrentFrame} from 'remotion';
import {Motor} from './motor';

export type Props = {muestras: number; sin?: string[]; momentos?: number[]; tomas: Record<string, [number, number]>};
let actual: {toma: string; m: Promise<Motor>} | null = null, lienzo: HTMLCanvasElement | null = null;
// redondea como Python (los medios van al par): si no, una toma que empieza en 14,35 s se corre un cuadro
const red = (x: number) => { const r = Math.round(x); return Math.abs(x % 1) === 0.5 && r % 2 ? r - 1 : r; };
export const Escena: React.FC<Props> = ({muestras, tomas, momentos, sin = []}) => {
  const n = useCurrentFrame(), f = momentos ? momentos[n] : n + 1, caja = useRef<HTMLDivElement>(null);      // cuadros globales, de 1 en adelante, como en Blender
  const lista = Object.entries(tomas).map(([n, [a, b]]) => ({n, a: red(a * 30) + 1, b: red(b * 30)}));
  const t = lista.find((x) => f >= x.a && f <= x.b) ?? [...lista].reverse().find((x) => x.b < f)!, k = Math.min(f, t.b) - t.a;      // en la pausa queda el último cuadro
  useEffect(() => {
    const h = delayRender(`cuadro ${f}`, {timeoutInMilliseconds: 240000});
    lienzo ??= Object.assign(document.createElement('canvas'), {width: 1080, height: 1920});
    if (caja.current && lienzo.parentNode !== caja.current) caja.current.appendChild(lienzo);
    if (actual?.toma !== t.n) { const antes = actual?.m; actual = {toma: t.n, m: (async () => { (await antes)?.suelta(); return Motor.carga(lienzo!, staticFile(`escena/${t.n}`), t.n, sin); })()}; }
    actual.m.then((m) => { m.dibuja(k, muestras); continueRender(h); }).catch(cancelRender);
  }, [f, k, t.n, muestras]);
  return <AbsoluteFill ref={caja} style={{backgroundColor: 'black'}} />;
};
