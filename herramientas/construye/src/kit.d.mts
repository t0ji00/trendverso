import type * as THREE from 'three';
export type Pieza = {g: string; m: string; col: string; p: number[]; ry: number; rot: number[] | null; esc: number[]; modo: 'cae' | 'lado' | 'brota' | 'arco' | 'gira'; donde?: (t: number) => THREE.Matrix4; alto: number; ti: number[]; anima: null | ((x: number, t: number) => {centro?: THREE.Vector3; eje?: THREE.Vector3; ang?: number; mueve?: number[]; esc?: number} | null | undefined); etapa: number; cae: number; nota: number; i: number; est: number};
export type Kit = {
  piezas: Pieza[]; geo: Map<string, THREE.BufferGeometry>; notas: {t: number; midi: number}[]; et: number[]; fin: number; dur: number; golpe: number; primeras: number[]; altas: number[]; alto: number; dia: number[];
  sueloQ: {tipo: string; radio: number; foso: [number, number] | null; cascada: boolean; mar: boolean; obra?: number}; tierra: {a: number[]; b: number[]; tierra: string; roca: number[][]};
  globosC: string[]; espirales: {a: number; b: number; x: number; z: number; r: number; y0: number; y1: number}[]; aros: {t: number; p: number[]; r: number; c: string}[]; chispasX: {t: number; p: number[]; n: number; f: number; c: string}[]; luces: number[][]; rocios: {de: Pieza; p: number[]; a: number; f: number}[];
  camaraEn(t: number): number[]; ojo(t: number): {ojo: THREE.Vector3; mira: THREE.Vector3; di: number}; suelo(q: object): void; reparte(): void; caja3(p: Pieza): THREE.Box3; matriz(p: Pieza): THREE.Matrix4;
};
export const Kit: {new (datos: object): Kit};
export const FOV: number, ETAPAS: number;
export const ss: (a: number, b: number, x: number) => number;
export const azar: (s: number) => () => number;
export const claves: (K: number[][], t: number, an?: number) => number[];
export const arma: (codigo: string, datos: object, correr: (codigo: string, K: Kit, T: typeof THREE) => void) => Kit;
