// My Marble World: un mundo de 10 islas que comparten los videos. Cada obra se diseña en su propia isla, centrada en (0, 0, 0); aquí se dice dónde queda, hacia dónde mira y cómo flota.
import * as THREE from 'three';
import {Kit} from './kit.mjs';

export type Lote = {pos: [number, number, number]; giro: number; K: Kit; t0?: number};
/** En el video largo: t0 de cada isla = segundo del video en que empezó; `vuelo` = segundos que tarda la cámara en llegar desde la isla anterior; `cierre` = segundos de paseo final alrededor del mundo.
 * lote: la que se construye; hechas: cuántas están completas; sombra: medio ancho que cubre el sol; t0: segundos que ya pasaron; vista: foto del mundo entero (luz = segundo cuya luz se usa). */
export type Mundo = {lotes: Lote[]; lote: number; hechas: number; sombra?: number; t0?: number; vacio?: boolean; vuelo?: number; cierre?: number; vista?: {ojo: [number, number, number]; mira: [number, number, number]; luz: number}};

const E = new THREE.Euler();
/** Vaivén de la isla j en el segundo t: sube, baja y se inclina apenas, cada una a su ritmo. */
export const vaiven = (j: number, t: number, M: THREE.Matrix4, hundido = 0) => {
  const f = j * 2.4, v = .52 + .09 * Math.sin(j * 5.3), y = .27 * Math.sin(t * v + f) + .07 * Math.sin(t * v * 2.3 + f * 2) + hundido;
  return M.makeRotationFromEuler(E.set(.0125 * Math.sin(t * v * .8 + f * 1.7), 0, .0125 * Math.cos(t * v * .67 + f))).setPosition(.08 * Math.sin(t * v * .5 + f * 3), y, .08 * Math.cos(t * v * .45 + f));
};

/** Puente colgante de tablas: sus puntas van pegadas a las dos islas, y el medio se mece. Devuelve la función que lo pone en su sitio. */
export const puente = (a: Lote, b: Lote, m: THREE.Material, soga: THREE.Material, G: THREE.Object3D) => {
  const A0 = new THREE.Vector3(...a.pos), B0 = new THREE.Vector3(...b.pos), d = B0.clone().sub(A0).setY(0).normalize(), ra = a.K.sueloQ.radio - .35, rb = b.K.sueloQ.radio - .35, L = A0.distanceTo(B0) - ra - rb, n = Math.round(L / .30), giro = Math.atan2(d.x, d.z), lado = new THREE.Vector3(d.z, 0, -d.x);
  const inst = (g: THREE.BufferGeometry, k: THREE.Material, c: number) => { const x = new THREE.InstancedMesh(g, k, c); x.castShadow = x.receiveShadow = true; x.frustumCulled = false; G.add(x); return x; }, c = new THREE.Color();
  const tab = inst(new THREE.BoxGeometry(1.1, .07, .23), m, n + 1), pos = inst(new THREE.CylinderGeometry(.08, .1, 1, 10), m, 4), S = 26, sog = inst(new THREE.CylinderGeometry(.028, .028, 1, 6), soga, S * 4), tir = inst(new THREE.CylinderGeometry(.013, .013, 1, 5), soga, S * 2), far = inst(new THREE.IcosahedronGeometry(.085, 1), new THREE.MeshStandardMaterial({color: '#ffe2a8', emissive: '#ffb04a', emissiveIntensity: 1.6}), 8);
  for (let i = 0; i <= n; i++) tab.setColorAt(i, c.setHSL(.07, .35, .62 + .2 * Math.sin(i * 7.3)));
  const M = new THREE.Matrix4(), va = new THREE.Matrix4(), vb = new THREE.Matrix4(), q = new THREE.Quaternion(), Y = new THREE.Vector3(0, 1, 0), P = new THREE.Vector3(), Q = new THREE.Vector3(), U = new THREE.Vector3(1, 1, 1), e = new THREE.Euler();
  const barra = (x: THREE.InstancedMesh, i: number, p: THREE.Vector3, r: THREE.Vector3) => { const v = r.clone().sub(p), l = v.length(); x.setMatrixAt(i, M.compose(p.clone().add(r).multiplyScalar(.5), q.setFromUnitVectors(Y, v.normalize()), new THREE.Vector3(1, l, 1))); };
  return (t: number, ja: number, jb: number, tendido = 1) => {
    const punta = (l: Lote, j: number, V: THREE.Matrix4, s: number, o: THREE.Vector3) => o.copy(d).multiplyScalar(s).applyMatrix4(vaiven(j, t, V)).add(new THREE.Vector3(...l.pos)); punta(a, ja, va, ra, P); punta(b, jb, vb, -rb, Q);
    const en = (u: number, h = 0, l = 0) => { const c4 = 4 * u * (1 - u), w = c4 * .10 * Math.sin(t * 1.5 + u * 7 + ja); return P.clone().lerp(Q, u).add(new THREE.Vector3(0, .1 - L * .085 * c4 + w + h, 0)).addScaledVector(lado, l + c4 * .16 * Math.sin(t * .8 + ja * 2)); };
    for (let i = 0; i <= n; i++) tab.setMatrixAt(i, M.compose(en(i / n), q.setFromEuler(e.set(-.34 * (1 - 2 * i / n) * -1, giro, .05 * Math.sin(t * 1.5 + i * .4), 'YXZ')), U));
    for (let s = 0; s < 2; s++) { const l = s ? .55 : -.55; for (let i = 0; i < S; i++) { const u = i / S, v = (i + 1) / S; barra(sog, s * S + i, en(u, .62, l), en(v, .62, l)); barra(sog, (s + 2) * S + i, en(u, 0, l), en(v, 0, l)); barra(tir, s * S + i, en(u, 0, l), en(u, .62, l)); } for (const k of [0, 1]) pos.setMatrixAt(s * 2 + k, M.compose(en(k, .3, l), q.identity(), U)); for (let i = 0; i < 4; i++) far.setMatrixAt(s * 4 + i, M.compose(en((i + .5) / 4, .5, l * 1.05), q.identity(), U)); }
    // mientras se tiende, solo se ve lo que ya alcanzó
    if (tendido < 1) { const nada = M.makeScale(0, 0, 0), corta = (x: THREE.InstancedMesh, k: number) => { for (let i = 0; i < x.count; i++) if ((i % k + .5) / k > tendido) x.setMatrixAt(i, nada); }; corta(tab, n + 1); corta(sog, S); corta(tir, S); corta(far, 4); corta(pos, 2); }
    for (const x of [tab, pos, sog, tir, far]) x.instanceMatrix.needsUpdate = true;
  };
};

/** De las coordenadas de una isla a las del mundo, y al revés. */
export const alMundo = (l: Lote, v: THREE.Vector3) => v.applyAxisAngle(new THREE.Vector3(0, 1, 0), l.giro).add(new THREE.Vector3(...l.pos));
export const aIsla = (l: Lote, v: THREE.Vector3) => v.sub(new THREE.Vector3(...l.pos)).applyAxisAngle(new THREE.Vector3(0, 1, 0), -l.giro);
