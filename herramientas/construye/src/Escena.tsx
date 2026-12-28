import React, {useEffect, useRef} from 'react';
import {AbsoluteFill, cancelRender, continueRender, delayRender, staticFile, useCurrentFrame} from 'remotion';
import * as THREE from 'three';
import {arma, Kit} from './kit.mjs';
import {Motor} from './motor';
import {Mundo} from './mundo';

/** `carpeta` (dentro de public) trae obra.js y notas.json. `lista` son cuadros sueltos; si no, van desde `desde`. */
export type Props = {muestras: number; desde: number; carpeta?: string; cuadros?: number; lista?: number[]; ancho?: number; alto?: number};
let motor: Promise<Motor> | null = null, lienzo: HTMLCanvasElement | null = null;

const prepara = async (carpeta: string, muestras: number, ancho: number, alto: number) => {
  const pide = async (n: string) => { const r = await fetch(staticFile(`${carpeta}/${n}`)); if (!r.ok) throw new Error(`falta ${n}`); return r; };
  const datos = await (await pide('notas.json')).json(), codigo = await (await pide('obra.js')).text();
  const correr = (c: string, K: Kit, T: typeof THREE) => new Function('K', 'THREE', '"use strict";' + c)(K, T), K = arma(codigo, datos, correr);
  // mundo.json: las 10 islas, cuál se construye y cuántas están hechas
  const r = await fetch(staticFile(`${carpeta}/mundo.json`)).catch(() => null), def = r?.ok ? await r.json().catch(() => null) : null; let mundo: Mundo | null = null;
  if (def) mundo = {...def, lotes: await Promise.all(def.lotes.map(async (l: {pos: [number, number, number]; giro: number; obra?: string; suelo?: object; notas?: string}, i: number) => { if (i === def.lote) return {...l, K}; const suyas = l.notas ? await (await pide(l.notas)).json() : datos, k = new Kit(suyas); k.suelo(l.suelo ?? {}); if (l.obra) { correr(await (await pide(l.obra)).text(), k, THREE); if (l.notas) k.reparte(); } return {...l, giro: l.giro * Math.PI / 180, K: k}; }))};
  if (mundo) mundo.lotes[def.lote].giro = def.lotes[def.lote].giro * Math.PI / 180;
  return new Motor(lienzo!, muestras, K, ancho, alto, mundo);
};

export const Escena: React.FC<Props> = ({muestras, desde, carpeta = 'obra', lista, ancho = 1080, alto = Math.round(ancho * 16 / 9)}) => {
  const f = useCurrentFrame(), caja = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const h = delayRender(`cuadro ${f}`, {timeoutInMilliseconds: 240000});
    lienzo ??= Object.assign(document.createElement('canvas'), {width: ancho, height: alto});
    if (caja.current && lienzo.parentNode !== caja.current) caja.current.appendChild(lienzo);
    (motor ??= prepara(carpeta, muestras, ancho, alto)).then((m) => { m.dibuja(lista ? lista[f] : desde + f); continueRender(h); }).catch((e) => cancelRender(e));
  }, [f, muestras, desde, carpeta, lista, ancho, alto]);
  return <AbsoluteFill ref={caja} style={{backgroundColor: 'black'}} />;
};
