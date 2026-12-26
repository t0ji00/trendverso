import React, {useEffect, useRef} from 'react';
import {AbsoluteFill, cancelRender, continueRender, delayRender, staticFile, useCurrentFrame} from 'remotion';
import {Motor} from './motor';
let motor: Motor | null = null, lienzo: HTMLCanvasElement | null = null;
export type Props = {muestras: number; detalle: number; desde: number; carpeta?: string; cuadros?: number; lista?: number[]};
export const Escena: React.FC<Props> = ({muestras, detalle, desde, carpeta = 'cuadros', lista}) => {
  const f = useCurrentFrame(), caja = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const h = delayRender(`cuadro ${f}`, {timeoutInMilliseconds: 240000});
    lienzo ??= Object.assign(document.createElement('canvas'), {width: 1080, height: 1920}); if (caja.current && lienzo.parentNode !== caja.current) caja.current.appendChild(lienzo);
    (async () => { // mundo.glsl va junto a los cuadros: un mundo nuevo no obliga a volver a empaquetar
      if (!motor) { const r = await fetch(staticFile(`${carpeta}/mundo.glsl`)); if (!r.ok) throw new Error('falta mundo.glsl'); const mundo = '\n#line 1\n' + await r.text() + '\n'; motor ??= new Motor(lienzo!, {muestras, detalle, mundo, base: staticFile(carpeta)}); }
      await motor.dibuja(lista ? lista[f] : desde + f); })().then(() => continueRender(h)).catch(cancelRender);
  }, [f, muestras, detalle, desde, carpeta, lista]);
  return <AbsoluteFill ref={caja} style={{backgroundColor: 'black'}} />;
};
