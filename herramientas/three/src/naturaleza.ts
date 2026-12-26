// Naturaleza y ciudad hechas del lado de Three.js: Python solo dice qué, dónde y con qué semilla.
// motor.ts llama una vez por toma a naturaleza(pedidos, ctx), agrega `grupo` a la escena y llama actualiza(seg) en cada pasada. Todo depende solo de los segundos.
import * as THREE from 'three';

export type Pedido = {tipo: string; semilla: number; pos: [number, number, number]; giro: number; escala: number; vis?: number[]; datos: Record<string, any>};
export type Ctx = {fps: number; f0: number; cuadros: number; ojo: THREE.Vector3; material: (nombre: string, base: THREE.MeshStandardMaterialParameters, tv?: Record<string, any>) => THREE.Material};
type Pieza = {objeto: THREE.Object3D; actualiza?: (seg: number) => void};

const semilla = (n: number) => () => { n = (n + 0x6d2b79f5) | 0; let t = Math.imul(n ^ (n >>> 15), 1 | n); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const RUIDO2 = `
float h1(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float r2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h1(i), h1(i + vec2(1., 0.)), f.x), mix(h1(i + vec2(0., 1.)), h1(i + vec2(1.)), f.x), f.y); }
float r2f(vec2 p){ return .55 * r2(p) + .3 * r2(p * 2.3 + 7.1) + .15 * r2(p * 5.1 + 3.7); }`;

/** agrega trozos de shader a un material ya vestido por el motor, sin perder lo que el motor le puso */
function retoca(M: THREE.Material, clave: string, uniforms: Record<string, THREE.IUniform>, trozos: [('vertexShader' | 'fragmentShader'), string, string][]) {
  const antes = M.onBeforeCompile, llave = M.customProgramCacheKey.bind(M); M.customProgramCacheKey = () => llave() + clave;
  M.onBeforeCompile = (sh, r) => { antes.call(M, sh, r); Object.assign(sh.uniforms, uniforms); for (const [q, a, b] of trozos) { if (!sh[q].includes(a)) throw new Error('naturaleza: falta en el shader ' + a); sh[q] = sh[q].replace(a, a + '\n' + b); } };
}

type Caja = {x: number; z: number; w: number; d: number; h: number};

/** ciudad vista desde arriba: fachadas con ventanas hundidas, cornisas, retranqueos, azoteas con tanques, equipos y antenas, y sombra de unos edificios sobre otros */
function ciudad(pe: Pedido, ctx: Ctx): Pieza {
  const D0 = pe.datos, Z0 = D0.piso as number, enc = D0.encendidas as number, K = D0.oscuro as number, B: Caja[] = [];
  // dos edificios en el mismo lote parpadean donde sus fachadas casi coinciden: queda el más alto
  for (const b of (D0.cajas as number[][]).map((q) => ({x: q[0], z: -q[1], w: q[2], d: q[3], h: q[4]})).sort((a, b) => b.h - a.h)) if (!B.some((a) => Math.min(a.x + a.w / 2, b.x + b.w / 2) - Math.max(a.x - a.w / 2, b.x - b.w / 2) > 0.3 && Math.min(a.z + a.d / 2, b.z + b.d / 2) - Math.max(a.z - a.d / 2, b.z - b.d / 2) > 0.3)) B.push(b);
  const Ls = D0.sol as number[] | undefined, sol = new THREE.Vector3(0, 1, 0); if (Ls) sol.set(Ls[0], Ls[2], -Ls[1]).normalize();
  // altura hasta donde llega la sombra de los demás edificios en un punto (se calcula una vez, no por cuadro)
  const hz = Math.hypot(sol.x, sol.z), ux = hz > 1e-3 ? sol.x / hz : 0, uz = hz > 1e-3 ? sol.z / hz : 0, sube = hz > 1e-3 ? sol.y / hz : 9, alto = Math.max(...B.map((b) => b.h)), R = 34, celda = new Map<string, number[]>(), kc = (a: number, b: number) => a + ',' + b;
  B.forEach((b, i) => { for (let a = Math.floor((b.x - b.w / 2) / R); a <= Math.floor((b.x + b.w / 2) / R); a++) for (let e = Math.floor((b.z - b.d / 2) / R); e <= Math.floor((b.z + b.d / 2) / R); e++) { const k = kc(a, e); celda.get(k)?.push(i) ?? celda.set(k, [i]); } });
  const sombra = (x: number, z: number, yo: number) => {
    if (!Ls || sube > 8) return 0; let m = 0; const fin = Math.min(260, alto / Math.max(0.05, sube)), visto = new Set<number>();
    for (let t = 0; t < fin; t += R * 0.45) for (const i of celda.get(kc(Math.floor((x + ux * t) / R), Math.floor((z + uz * t) / R))) ?? []) {
      if (i === yo || visto.has(i)) continue; visto.add(i); const b = B[i]; let a0 = 0, a1 = 1e9;
      for (const [o, u, c, q] of [[x, ux, b.x, b.w / 2], [z, uz, b.z, b.d / 2]]) { if (Math.abs(u) < 1e-6) { if (Math.abs(o - c) > q) a1 = -1; continue; } const f = (c - q - o) / u, g = (c + q - o) / u; a0 = Math.max(a0, Math.min(f, g)); a1 = Math.min(a1, Math.max(f, g)); }
      if (a1 > a0) m = Math.max(m, b.h - a0 * sube);
    }
    return m;
  };
  const po: number[] = [], no: number[] = [], co: number[] = [], fa: number[] = [], ga: number[] = [], ix: number[] = [];
  const cuadro = (a: number[][], n: number[], c: THREE.Color, F: number[][], G: number[][]) => { const o = po.length / 3; for (let i = 0; i < 4; i++) { po.push(...a[i]); no.push(...n); co.push(c.r, c.g, c.b); fa.push(...F[i]); ga.push(...G[i]); } ix.push(o, o + 1, o + 2, o, o + 2, o + 3); };
  /** caja con fachadas de tipo t y techo de tipo tt (9 = liso, 8 = azotea); hs = sombra recibida en cada esquina o un solo valor */
  const bloque = (x: number, z: number, y0: number, w: number, dd: number, h: number, c: THREE.Color, sd: number, t: number, tt: number, yo: number, propia = false) => {
    const X = w / 2, D = dd / 2, S = t < 8 ? 4 : 1, hs0 = propia ? 0 : sombra(x, z, yo);
    for (const [nx, nz, ax, az, bx, bz, L] of [[0, 1, -X, D, X, D, w], [1, 0, X, D, X, -D, dd], [0, -1, X, -D, -X, -D, w], [-1, 0, -X, -D, -X, D, dd]]) for (let k = 0; k < S; k++) {
      const q0 = k / S, q1 = (k + 1) / S, P0 = [x + ax + (bx - ax) * q0, z + az + (bz - az) * q0], P1 = [x + ax + (bx - ax) * q1, z + az + (bz - az) * q1], s0 = S > 1 ? sombra(P0[0] + nx * 0.1, P0[1] + nz * 0.1, yo) : hs0, s1 = S > 1 ? sombra(P1[0] + nx * 0.1, P1[1] + nz * 0.1, yo) : hs0;
      cuadro([[P0[0], Z0 + y0, P0[1]], [P1[0], Z0 + y0, P1[1]], [P1[0], Z0 + y0 + h, P1[1]], [P0[0], Z0 + y0 + h, P0[1]]], [nx, 0, nz], c, [[q0 * L, 0, L, h], [q1 * L, 0, L, h], [q1 * L, h, L, h], [q0 * L, h, L, h]], [[sd, t, s0, y0], [sd, t, s1, y0], [sd, t, s1, y0], [sd, t, s0, y0]]);
    }
    const T = tt === 8 ? 3 : 1; for (let i = 0; i < T; i++) for (let j = 0; j < T; j++) { const E = [[i, j + 1], [i + 1, j + 1], [i + 1, j], [i, j]].map(([a, b]) => [x - X + (w * a) / T, z - D + (dd * b) / T]); cuadro(E.map((e) => [e[0], Z0 + y0 + h, e[1]]), [0, 1, 0], c, E.map((e) => [e[0] - x + X, e[1] - z + D, w, dd]), E.map((e) => [sd, tt, T > 1 ? sombra(e[0], e[1], yo) : hs0, y0 + h])); }
  };
  const tubo = (x: number, z: number, y0: number, r0: number, r1: number, h: number, c: THREE.Color, sd: number, n = 12) => { for (let i = 0; i < n; i++) { const a = (i / n) * 2 * Math.PI, b = ((i + 1) / n) * 2 * Math.PI, m = (a + b) / 2, P = (q: number, r: number, y: number) => [x + r * Math.cos(q), Z0 + y, z + r * Math.sin(q)], G = [sd, 9, 0, y0], F = [0, 0, 1, 1]; cuadro([P(b, r0, y0), P(a, r0, y0), P(a, r1, y0 + h), P(b, r1, y0 + h)], [Math.cos(m), 0.2, Math.sin(m)], c, [F, F, F, F], [G, G, G, G]); } };
  const gris = (v: number, k = 1) => new THREE.Color(v * k, v * k * 0.98, v * k * 0.95);
  const pal = [[0.5, 0.45, 0.38], [0.42, 0.41, 0.39], [0.55, 0.5, 0.42], [0.36, 0.2, 0.14], [0.45, 0.29, 0.2], [0.3, 0.33, 0.35], [0.58, 0.55, 0.5], [0.48, 0.38, 0.27]];
  B.forEach((b, i) => {
    const r = semilla(pe.semilla * 104729 + i * 7919 + 13), sd = r() * 97, lejos = Math.hypot(b.x, b.z), q = r(), t = b.h > 34 ? (q < 0.45 ? 1 : q < 0.75 ? 3 : 0) : q < 0.45 ? 0 : q < 0.8 ? 2 : 3, base = pal[t === 2 ? 3 + Math.floor(r() * 2) + (r() < 0.3 ? 4 : 0) : t === 1 ? 5 : Math.floor(r() * 8)] ?? pal[0], v = 0.8 + 0.4 * r(), c = new THREE.Color(base[0] * v * K, base[1] * v * K, base[2] * v * K);
    const re = b.h > 26 && r() < 0.55, h1 = re ? b.h * (0.55 + 0.25 * r()) : b.h, cla = c.clone().multiplyScalar(1.22), os = gris(0.2, K);
    bloque(b.x, b.z, 0, b.w, b.d, h1, c, sd, t, 8, i); let w = b.w, dd = b.d, x = b.x, z = b.z;
    const pretil = (W: number, D: number, y: number) => { const sa = 0.12 + 0.5 * (lejos / 330) ** 2, gr = 0.3 + sa;      // cuánto sobresale: lo lejano necesita más para que no parpadee contra la fachada
      for (const [ox, oz, pw, pd] of [[0, D / 2 + sa - gr / 2, W + 2 * sa, gr], [0, -D / 2 - sa + gr / 2, W + 2 * sa, gr], [W / 2 + sa - gr / 2, 0, gr, D], [-W / 2 - sa + gr / 2, 0, gr, D]]) bloque(x + ox, z + oz, y - 0.45, pw, pd, 1.35, cla, sd, 9, 9, i); };
    if (lejos < 420) pretil(w, dd, h1);
    if (re) { w *= 0.62 + 0.2 * r(); dd *= 0.62 + 0.2 * r(); x += (b.w - w) * 0.3 * (r() - 0.5); z += (b.d - dd) * 0.3 * (r() - 0.5); bloque(x, z, h1, w, dd, b.h - h1, c, sd + 3, t, 8, i); if (lejos < 420) pretil(w, dd, b.h); }
    const en = (m: number) => [x + (r() - 0.5) * (w - m), z + (r() - 0.5) * (dd - m)] as const, a = en(5); bloque(a[0], a[1], b.h, 2.6 + r(), 2.4 + r(), 2.4 + 0.6 * r(), c.clone().multiplyScalar(0.85), sd, 9, 9, i);
    if (lejos < 460) {
      for (let k = 0; k < 2 + Math.floor(r() * 4); k++) { const e = en(3); bloque(e[0], e[1], b.h, 0.9 + 0.9 * r(), 0.8 + 0.6 * r(), 0.7 + 0.6 * r(), gris(0.38 + 0.2 * r(), K), sd, 9, 9, i); }
      if (t !== 1 && r() < 0.6) { const e = en(4.5); for (const [u, o] of [[-0.8, -0.8], [0.8, -0.8], [0.8, 0.8], [-0.8, 0.8]]) bloque(e[0] + u, e[1] + o, b.h, 0.14, 0.14, 1.7, os, sd, 9, 9, i); const ct = r() < 0.5 ? new THREE.Color(0.3 * K, 0.19 * K, 0.11 * K) : gris(0.5, K); tubo(e[0], e[1], b.h + 1.6, 1.25, 1.2, 2.3, ct, sd); tubo(e[0], e[1], b.h + 3.9, 1.35, 0.02, 0.8, os, sd); }
      if (r() < 0.45) { const e = en(3), h = 3 + 6 * r(); bloque(e[0], e[1], b.h, 0.09, 0.09, h, os, sd, 9, 9, i); bloque(e[0], e[1], b.h + h * 0.8, 1.3, 0.05, 0.05, os, sd, 9, 9, i); bloque(e[0], e[1], b.h + h * 0.65, 0.9, 0.05, 0.05, os, sd, 9, 9, i); if (b.h > 40) bloque(e[0], e[1], b.h + h, 0.42, 0.42, 0.42, os, sd, 10, 10, i); }
    }
    if (lejos < 190 && (t === 0 || t === 2)) { const n = Math.max(1, Math.floor(b.w / 2.3)), pi = Math.max(1, Math.round(h1 / 3)), hp = h1 / pi, cw = b.w / n, cs = [Math.floor(r() * n), Math.floor(r() * n)]; for (const k of new Set(cs)) for (let f = 1; f < pi; f++) { const bx = b.x - b.w / 2 + (k + 0.5) * cw; bloque(bx, b.z + b.d / 2 + 0.5, f * hp - 0.02, cw * 0.86, 1, 0.14, cla, sd, 9, 9, i); bloque(bx, b.z + b.d / 2 + 0.97, f * hp + 0.12, cw * 0.86, 0.05, 0.85, r() < 0.5 ? os : cla, sd, 9, 9, i); } }
  });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(po, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(no, 3)); g.setAttribute('tinte', new THREE.Float32BufferAttribute(co, 3)); g.setAttribute('fa', new THREE.Float32BufferAttribute(fa, 4)); g.setAttribute('ga', new THREE.Float32BufferAttribute(ga, 4)); g.setIndex(ix);
  const seg = {value: 0}, M = ctx.material('ciudad', {color: 0xffffff, roughness: 0.92, metalness: 0, side: THREE.DoubleSide}, D0.bruma ? {bruma: D0.bruma} : {});
  retoca(M, 'ciudad', {cjL: {value: enc}, cj0: {value: Z0 * pe.escala + pe.pos[2]}, cjS: seg}, [
    ['vertexShader', '#include <common>', `attribute vec3 tinte; attribute vec4 fa, ga; varying vec3 cjvc, cjvn, cjvp; varying vec4 cjvf, cjvg;`],
    ['vertexShader', '#include <begin_vertex>', `cjvc = tinte; cjvf = fa; cjvg = ga; cjvn = normalize(mat3(modelMatrix) * normal); cjvp = (modelMatrix * vec4(position, 1.)).xyz;`],
    ['fragmentShader', '#include <common>', `varying vec3 cjvc, cjvn, cjvp; varying vec4 cjvf, cjvg; uniform float cjL, cj0, cjS; ${RUIDO2.replace(/\bh1\b/g, 'cjh').replace(/\br2f\b/g, 'cjf').replace(/\br2\b/g, 'cjr')}
      float cjc(vec2 p, vec4 r, vec2 s){ vec2 a = smoothstep(r.xy - s, r.xy + s, p) * (1. - smoothstep(r.zw - s, r.zw + s, p)); return a.x * a.y; }`],
    ['fragmentShader', '#include <color_fragment>', `vec3 cjA, cjE, cjN; float cjR, cjM, cjO, cjX;
      {
        vec3 n = normalize(cjvn), v = normalize(cameraPosition - cjvp), alb = cjvc, emi = vec3(0.), nf = n; float rug = .92, met = 0.; float sd = cjvg.x, t = floor(cjvg.y + .5), y = cjvp.y - cj0, oc = 1.;
        float man = cjf(cjvp.xz * .35 + cjvp.y * .21 + sd), fino = cjf((abs(n.y) > .5 ? cjvp.xz : vec2(cjvf.x, cjvf.y)) * 2.7 + sd);
        if (t < 7.5) {
          float cw = t < .5 ? 2.3 : t < 1.5 ? 1.55 : t < 2.5 ? 2.3 : 3.1, nx = max(1., floor(cjvf.z / cw)), ny = max(1., floor(cjvf.w / 3. + .5)); vec2 tam = vec2(cjvf.z / nx, cjvf.w / ny), g = cjvf.xy / tam, id = floor(g), f = fract(g) * tam;
          vec4 r = t < .5 ? vec4(.27 * tam.x, .85, .73 * tam.x, 2.45) : t < 1.5 ? vec4(.05, .08, tam.x - .05, tam.y - .08) : t < 2.5 ? vec4(.30 * tam.x, .8, .70 * tam.x, 2.4) : vec4(.04, 1., tam.x - .04, 2.5); r.w = min(r.w, tam.y - .2);
          vec3 ta = normalize(cross(vec3(0., 1., 0.), n)); float vn_ = max(.12, dot(v, n)), ho = t < .5 ? .30 : t < 1.5 ? .05 : t < 2.5 ? .22 : .18; vec2 dv = vec2(dot(v, ta), v.y) / vn_ * ho, s = max(fwidth(f) * .5, vec2(.004)); s = min(s, vec2(.4));
          float hueco = cjc(f, r, s), vid = cjc(f - dv, r, s) * hueco, z = cjh(id + sd * 13.7), z2 = cjh(id * 1.7 + sd * 5.1 + 40.);
          alb *= .74 + .5 * man; if (t > 1.5 && t < 2.5) { vec2 la = cjvf.xy / vec2(.44, .15); la.x += .5 * mod(floor(la.y), 2.); float q = smoothstep(1.4, .3, max(fwidth(la.x), fwidth(la.y))); vec2 lf = fract(la); alb *= mix(1., (.78 + .4 * cjh(floor(la))) * (lf.y < .14 || lf.x < .05 ? 1.35 : 1.), q); }
          alb *= 1. - .42 * smoothstep(.45, .85, cjr(vec2(cjvf.x * 1.9 + sd, cjvf.y * .09))) * smoothstep(0., .5, r.y - f.y + 1.2);      // chorreones de lluvia
          alb = mix(alb, alb * 1.28, (1. - smoothstep(.10, .10 + s.y * 2., abs(f.y - r.y + .1))) * step(r.x - .12, f.x) * step(f.x, r.z + .12) * (t < 2.5 && t != 1. ? 1. : 0.));      // alféizar
          alb *= 1. - .35 * (1. - smoothstep(.03, .03 + s.y * 2., f.y)) * (t == 1. ? 0. : 1.);      // junta entre pisos
          oc = mix(1., .42, hueco * (1. - vid)); vec2 w = (f - dv - r.xy) / (r.zw - r.xy);
          float marco = max(1. - smoothstep(.035, .035 + s.x * 1.5, min(abs(w.x - .5) * (r.z - r.x), min(w.x, 1. - w.x) * (r.z - r.x))), 1. - smoothstep(.035, .035 + s.y * 1.5, min(w.y, 1. - w.y) * (r.w - r.y))) * vid;
          vec3 nn = normalize(n + (cjh(id + sd) - .5) * .035 * ta + vec3(0., (z2 - .5) * .03, 0.));
          float cort = step(.45, z2) * step(w.y, 1.) * step(1. - (z2 - .4) * 1.2, w.y); vec3 den = mix(vec3(.018, .02, .024), vec3(.30, .27, .22) * cjvc.g * 2., cort * .8) ;
          float z3 = cjh(id * 2.3 + sd * 3.1), lit = step(1. - cjL * (.35 + 1.3 * cjh(vec2(sd, id.y * .37))), z); if (z3 > .965) lit = step(.5, fract(cjS / 9. + z * 7.)) * step(.001, cjL); vec3 ci = z2 < .62 ? vec3(1., .58, .26) : z2 < .88 ? vec3(1., .80, .54) : vec3(.66, .82, 1.); vec3 dentro = ci * (.35 + .9 * w.y * w.y) * (.65 + .6 * cjh(id * 3.1 + sd)) * (1. - .55 * cort) * (.75 + .5 * cjr(w * vec2(3., 2.) + z * 50.));
          alb = mix(alb, den, vid * (1. - marco)); alb = mix(alb, vec3(.09) + cjvc * .25, marco * (t == 1. ? .8 : .6)); { float vi = vid * (1. - marco); rug = mix(rug, .07, vi); nf = normalize(mix(n, nn, vi)); if (t > .5 && t < 1.5) { met = .55 * vi; alb = mix(alb, vec3(.34, .37, .40), vi * .7); } } emi = dentro * lit * vid * (1. - marco) * .95;
          oc *= mix(.72, 1., smoothstep(0., .8, cjvf.w - cjvf.y));
        } else if (t < 8.5) { alb = mix(vec3(.16, .155, .15), cjvc, .30) * (.55 + .8 * man) * (.85 + .3 * fino); vec2 q = abs(cjvf.xy / cjvf.zw - .5) * 2.; alb *= 1. - .4 * smoothstep(.55, .75, cjr(cjvf.xy * .45 + sd)); oc = mix(1., .62, smoothstep(.8, 1., max(q.x, q.y))); }
        else if (t < 9.5) alb *= .72 + .5 * fino; else { float pu = pow(.5 + .5 * sin(cjS * 3.6 + sd), 6.); alb = vec3(.05, .004, .003); emi = vec3(9., .35, .18) * (.06 + pu); }
        float ex = smoothstep(-.35, .35, (t < 7.5 ? cjvf.y + cjvg.w : t < 8.5 ? cjvg.w : y) - cjvg.z);
        oc *= mix(.32, 1., smoothstep(-2., 26., y));
        cjA = alb; cjE = emi; cjR = rug; cjM = met; cjN = nf; cjO = oc; cjX = ex; }
      diffuseColor.rgb = cjA;`],
    ['fragmentShader', '#include <roughnessmap_fragment>', 'roughnessFactor = cjR;'], ['fragmentShader', '#include <metalnessmap_fragment>', 'metalnessFactor = cjM;'],
    ['fragmentShader', '#include <normal_fragment_maps>', 'normal = normalize((viewMatrix * vec4(cjN, 0.)).xyz);'], ['fragmentShader', '#include <emissivemap_fragment>', 'totalEmissiveRadiance += cjE;'],
    // la sombra de unos edificios sobre otros viene calculada en la malla: la del sol del motor solo llega a unos metros de los personajes
    ['fragmentShader', '#include <aomap_fragment>', 'reflectedLight.directDiffuse *= cjX; reflectedLight.directSpecular *= cjX; reflectedLight.indirectDiffuse *= cjO; reflectedLight.indirectSpecular *= mix(.35, 1., cjO);'],
  ]);
  const o = new THREE.Mesh(g, M); o.name = 'ciudad'; o.castShadow = o.receiveShadow = false; o.frustumCulled = false; return {objeto: o, actualiza: (t) => { seg.value = t; }};
}

// ───────── árboles y arbustos
/** ramita con hojas (alfa = forma; rojo-verde-azul = claridad de cada hoja), hecha por cuenta: no hay archivos que cargar */
let RAMITA: THREE.DataTexture | null = null;
function ramita() {
  if (RAMITA) return RAMITA; const N = 256, D = new Uint8Array(N * N * 4), r = semilla(77), H: number[][] = [], T: number[][] = [];
  const pon = (x: number, y: number, a: number, L: number) => H.push([x, y, a, L, 0.21 + 0.05 * r(), 0.62 + 0.7 * r()]);
  // tres tallitos que salen del mismo punto, cada uno con hojas sueltas a los lados: entre hoja y hoja se ve el cielo
  for (const [ang, lar] of [[-0.62, 0.66], [0.66, 0.62], [0.02, 0.84]]) for (let i = 0; i < 8; i++) { const u = 0.22 + (0.78 * i) / 7, s = i % 2 ? 1 : -1, x = 0.5 + Math.sin(ang) * lar * u, y = 0.03 + Math.cos(ang) * lar * u; pon(x, y, i === 7 ? ang : ang + s * (0.8 + 0.35 * r()), (0.17 + 0.045 * r()) * (i === 7 ? 1.05 : 1)); T.push([ang, lar]); }
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const x = (i + 0.5) / N, y = (j + 0.5) / N; let A = 0, C = 0.8;
    for (const [hx, hy, a, L, an, cl] of H) {
      const dx = x - hx, dy = y - hy, t = (dx * Math.sin(a) + dy * Math.cos(a)) / L; if (t < 0 || t > 1) continue; const w = dx * Math.cos(a) - dy * Math.sin(a), W = an * L * Math.pow(Math.sin(Math.PI * Math.pow(t, 0.72)), 0.9), e = (W - Math.abs(w)) * N * 0.7;
      if (e <= 0) continue; A = Math.max(A, Math.min(1, e)); C = cl * (0.82 + 0.3 * (Math.abs(w) / Math.max(W, 1e-4)) * (w > 0 ? 1 : 0.55)) * (Math.abs(w) < 0.003 ? 1.22 : 1);
    }
    for (const [ang, lar] of T) { const t = (x - 0.5) * Math.sin(ang) + (y - 0.03) * Math.cos(ang), w = (x - 0.5) * Math.cos(ang) - (y - 0.03) * Math.sin(ang); if (t > 0 && t < lar && Math.abs(w) < 0.005 && A < 0.5) { A = 1; C = 0.5; } }
    const o = (j * N + i) * 4, c = Math.min(255, C * 170); D[o] = D[o + 1] = D[o + 2] = c; D[o + 3] = A * 255;
  }
  RAMITA = new THREE.DataTexture(D, N, N); RAMITA.magFilter = THREE.LinearFilter; RAMITA.minFilter = THREE.LinearMipmapLinearFilter; RAMITA.generateMipmaps = true; RAMITA.anisotropy = 4; RAMITA.needsUpdate = true; return RAMITA;
}
type Rama = {a: THREE.Vector3; b: THREE.Vector3; ra: number; rb: number; da?: THREE.Vector3; db?: THREE.Vector3};
/** un árbol o arbusto de 1 unidad de escala (el árbol mide unos 5,5 m). lod 0 = cerca, 1 = medio, 2 = lejos */
function planta(clase: string, variante: number, lod: number) {
  const r = semilla(variante * 9176 + (clase === 'arbol' ? 5 : 900)), R: Rama[] = [], hojas: THREE.Vector3[] = [], Y = new THREE.Vector3(0, 1, 0), v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
  if (clase === 'arbol') {
    const crece = (p: THREE.Vector3, d: THREE.Vector3, L: number, ra: number, g: number) => {
      const n = g === 0 ? 4 : 3; let q = p.clone(), k = ra; const e = d.clone(), i0 = R.length;
      for (let i = 0; i < n; i++) { e.add(v((r() - 0.5) * 0.28, 0.05 * g, (r() - 0.5) * 0.28)).normalize(); const s = q.clone().addScaledVector(e, L / n), kb = ra * (1 - (0.34 * (i + 1)) / n); R.push({a: q, b: s, ra: g === 0 && i === 0 ? k * 1.55 : k, rb: kb}); if (g >= 3 || (g === 2 && i > 0)) hojas.push(s); q = s; k = kb; }
      // en cada unión los dos tramos comparten el mismo anillo: así no se abre una rendija al doblar
      for (let i = i0; i + 1 < R.length; i++) R[i].db = R[i + 1].da = R[i].b.clone().sub(R[i].a).normalize().add(R[i + 1].b.clone().sub(R[i + 1].a).normalize()).normalize();
      if (g === 4) return; const m = g === 0 ? 5 : g === 1 ? 3 : 2 + (r() < 0.55 ? 1 : 0), g0 = r() * 6.283;
      for (let i = 0; i < m; i++) {
        const az = g0 + (i * 6.283) / m + (r() - 0.5) * 0.7, ab = g === 0 ? (i === 0 ? 0.12 : 0.62 + 0.38 * r()) : 0.42 + 0.42 * r(), la = v(Math.cos(az), 0, Math.sin(az)), nd = e.clone().multiplyScalar(Math.cos(ab)).addScaledVector(la.addScaledVector(e, -la.dot(e)).normalize(), Math.sin(ab)).add(v(0, 0.10, 0)).normalize();
        crece(q, nd, L * (g === 0 ? 0.72 : 0.76) * (0.82 + 0.36 * r()), k * (g === 0 ? 0.6 : 0.66), g + 1);
      }
    };
    crece(v(0, -0.25, 0), v(0.04, 1, 0.03).normalize(), 1.85, 0.155, 0);
  } else if (clase === 'mata') for (let i = 0; i < 700; i++) { const d = v(r() - 0.5, r() - 0.5, r() - 0.5).normalize(); hojas.push(d.multiplyScalar(0.78 + 0.14 * Math.sin(d.x * 5 + variante) * Math.sin(d.y * 4 + 2) * Math.sin(d.z * 5 + 1) + 0.1 * r())); }
  else if (clase === 'seto') for (let i = 0; i < 900; i++) { const c = [r() - 0.5, r() - 0.5, r() - 0.5], w = r(); if (w < 0.36) c[2] = 0.46; else if (w < 0.72) c[2] = -0.46; else c[1] = 0.46; hojas.push(v(c[0], c[1] + 0.5, c[2])); }
  else for (let i = 0; i < 9; i++) { const a = r() * 6.283, q = 0.62 * Math.sqrt(r()), c = v(q * Math.cos(a), 0.34 + 0.4 * r() * (1 - q), q * Math.sin(a) * 0.8), t = 0.24 + 0.2 * r(); if (lod === 0) R.push({a: v(c.x * 0.15, -0.1, c.z * 0.15), b: c.clone().multiplyScalar(0.45), ra: 0.018, rb: 0.006}); for (let j = 0; j < 14; j++) hojas.push(c.clone().add(v(r() - 0.5, r() - 0.5, r() - 0.5).normalize().multiplyScalar(t * (0.6 + 0.4 * r())))); }
  const cen = v(0, 0, 0), B = new THREE.Box3().setFromPoints(hojas), tam = B.getSize(v(0, 0, 0)).multiplyScalar(0.5).addScalar(0.15); B.getCenter(cen);
  // madera
  const po: number[] = [], no: number[] = [], co: number[] = [], ix: number[] = [], lados = [9, 6, 4][lod], minimo = [0, 0.016, 0.026][lod];
  const ca: number[] = [];
  for (const q of R) { if (q.ra < minimo) continue; const d = q.b.clone().sub(q.a).normalize(), eje = Math.abs(d.x) > 0.9 ? v(0, 0, 1) : v(1, 0, 0), n = q.ra < 0.05 ? Math.max(3, lados - 3) : lados, o = po.length / 3;
    for (let k = 0; k < 2; k++) { const dk = (k ? q.db : q.da) ?? d, u = eje.clone().cross(dk).normalize(), w = dk.clone().cross(u); for (let i = 0; i <= n; i++) { const a = (i / n) * 6.283185, m = u.clone().multiplyScalar(Math.cos(a)).addScaledVector(w, Math.sin(a)), c = k ? q.b : q.a, r0 = k ? q.rb : q.ra, ra = r0 * (1 + 0.09 * Math.min(1, r0 / 0.1) * (Math.sin(a * 3 + 1) + 0.5 * Math.sin(a * 5))), y = c.y; po.push(c.x + m.x * ra, y + m.y * ra, c.z + m.z * ra); no.push(m.x, m.y, m.z); ca.push(a / 6.283185, y); const s = 0.6 + 0.4 * Math.min(1, Math.max(0, (cen.y - y) / tam.y - 0.4)); co.push(s, s, s); } }
    for (let i = 0; i < n; i++) ix.push(o + i, o + i + n + 1, o + i + 1, o + i + 1, o + i + n + 1, o + i + n + 2); }
  // relleno oscuro para que no se vea a través de una mata o un seto
  if (clase === 'mata' || clase === 'seto') { const f = clase === 'mata' ? new THREE.IcosahedronGeometry(0.72, 2) : new THREE.BoxGeometry(1, 0.9, 0.84).translate(0, 0.45, 0), F = f.index ? f.toNonIndexed() : f, a = F.attributes; for (let i = 0; i < a.position.count; i++) { po.push(a.position.getX(i), a.position.getY(i), a.position.getZ(i)); no.push(a.normal.getX(i), a.normal.getY(i), a.normal.getZ(i)); ca.push(0, 0); co.push(0.10, 0.26, 0.09); ix.push(i); } }
  let madera: THREE.BufferGeometry | null = null; if (ix.length) { madera = new THREE.BufferGeometry(); madera.setAttribute('position', new THREE.Float32BufferAttribute(po, 3)); madera.setAttribute('normal', new THREE.Float32BufferAttribute(no, 3)); madera.setAttribute('color', new THREE.Float32BufferAttribute(co, 3)); madera.setAttribute('uv', new THREE.Float32BufferAttribute(ca, 2)); madera.setIndex(ix); }
  // hojas: tarjetas con una ramita cada una; la normal apunta hacia afuera de la copa para que la luz la modele como un volumen
  const [nn, tt, ss] = ({arbol: [[5200, 1700, 150], [0.42, 0.68, 1.6], 0.26], arbusto: [[1300, 420, 26], [0.3, 0.46, 0.98], 0.08], mata: [[1500, 520, 40], [0.36, 0.56, 1.2], 0.05], seto: [[900, 320, 30], [0.17, 0.28, 0.6], 0.012]} as Record<string, [number[], number[], number]>)[clase], n = nn[lod], t0 = tt[lod], sep = ss, P: number[] = [], N: number[] = [], C: number[] = [], U: number[] = [], M: number[] = [], I: number[] = [];
  for (let i = 0; i < n; i++) {
    const c = hojas[Math.floor(r() * hojas.length)].clone().add(v(r() - 0.5, r() - 0.5, r() - 0.5).multiplyScalar(2 * sep)), f = c.clone().sub(cen), q = Math.hypot(f.x / tam.x, f.y / tam.y, f.z / tam.z), fu = f.clone().divide(tam).normalize();
    const eje = v(r() - 0.5, r() - 0.5, r() - 0.5).normalize().addScaledVector(fu, 0.55).normalize(), up = v(r() - 0.5, 0.2 + r() * 0.8, r() - 0.5).addScaledVector(fu, 0.7); up.addScaledVector(eje, -up.dot(eje)).normalize(); const la = up.clone().cross(eje), t = t0 * (0.7 + 0.6 * r()) * 0.5, fase = r() * 6.283, cl = (0.42 + 0.58 * Math.min(1, q * q)) * (0.72 + 0.34 * (0.5 + 0.5 * f.y / tam.y)), ca = r() - 0.5, no_ = fu.clone().multiplyScalar(0.85).add(v((r() - 0.5) * 0.7, 0.18 + (r() - 0.5) * 0.5, (r() - 0.5) * 0.7)).normalize(), o = P.length / 3;
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const z = c.clone().addScaledVector(la, a * t).addScaledVector(up, b * t); P.push(z.x, z.y, z.z); N.push(no_.x, no_.y, no_.z); C.push(cl * (1 + 0.35 * ca), cl * (1 + 0.1 * ca), cl * (1 - 0.2 * ca)); U.push((a + 1) / 2, (b + 1) / 2); M.push(Math.min(1, q), fase); }
    I.push(o, o + 1, o + 2, o, o + 2, o + 3);
  }
  const G = new THREE.BufferGeometry(); G.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); G.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); G.setAttribute('color', new THREE.Float32BufferAttribute(C, 3)); G.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); G.setAttribute('mec', new THREE.Float32BufferAttribute(M, 2)); G.setIndex(I); return {madera, hojas: G};
}

function plantas(pe: Pedido, ctx: Ctx): Pieza {
  const D = pe.datos, g = new THREE.Group(), seg = {value: 0}, r = semilla(pe.semilla * 7717 + 3), aire = new THREE.Color(...((D.aire ?? [0, 0, 0]) as [number, number, number])), k = (D.k ?? 0) as number, tv = D.bruma ? {bruma: D.bruma} : {}, arbol = D.clase === 'arbol';
  const viento = `{ vec3 vb = instanceMatrix[3].xyz; float vh = max(position.y, 0.), vf_ = vb.x * .35 + vb.z * .27, vr = .6 + .4 * sin(viT * .5 + vb.x * .08 + vb.z * .05); transformed.xz += vr * .0034 * vh * vh * vec2(sin(viT * 1.3 + vf_), .6 * cos(viT * 1.05 + vf_ * 1.3));`;
  const mad = ctx.material('corteza_js', {color: new THREE.Color(0.19, 0.14, 0.098), roughness: 0.95, vertexColors: true}, {...tv, mancha: [0.8, 1.15]}), hoj = ctx.material('hojas_js', {color: 0xffffff, roughness: 0.62, map: ramita(), alphaTest: 0.36, side: THREE.DoubleSide, vertexColors: true}, tv);
  retoca(mad, 'viento', {viT: seg}, [['vertexShader', '#include <common>', 'uniform float viT; varying vec2 coU;'], ['vertexShader', '#include <begin_vertex>', 'coU = uv; ' + viento + ' }'],
    // corteza: surcos a lo largo del tronco, con relieve
    ['fragmentShader', '#include <common>', `varying vec2 coU; ${RUIDO2.replace(/\bh1\b/g, 'coh').replace(/\br2f\b/g, 'cof').replace(/\br2\b/g, 'cor')}
      float corteza(vec2 p){ float a = p.x * 6.2831853; vec2 q = vec2(cos(a), sin(a)); float w = cof(vec2(q.x * 3.1 + q.y * 1.7, p.y * 1.3)) * 1.6; return smoothstep(.18, .75, cof(vec2(q.x * 5.3 + w, p.y * 1.15 + q.y * 5.3)) ); }`],
    ['fragmentShader', '#include <color_fragment>', 'float coH = corteza(coU); diffuseColor.rgb *= mix(.42, 1.5, coH);'],
    ['fragmentShader', '#include <normal_fragment_maps>', '{ float h = coH * .035; vec3 sx = dFdx(-vViewPosition), sy = dFdy(-vViewPosition), r1 = cross(sy, normal), r2_ = cross(normal, sx); float de = dot(sx, r1); normal = normalize(abs(de) * normal - sign(de) * (dFdx(h) * r1 + dFdy(h) * r2_)); }']]);
  retoca(hoj, 'hojas', {viT: seg, hoA: {value: aire}, hoK: {value: k}}, [
    ['vertexShader', '#include <common>', 'uniform float viT; attribute vec2 mec; varying float hoQ;'], ['vertexShader', '#include <begin_vertex>', viento + ` transformed += vr * ${arbol ? '.022' : '.012'} * vec3(sin(viT * 4.3 + mec.y + vf_), .7 * sin(viT * 5.1 + mec.y * 1.7), cos(viT * 3.9 + mec.y * 2.3)); hoQ = mec.x; }`],
    ['fragmentShader', '#include <common>', 'varying float hoQ; uniform vec3 hoA; uniform float hoK;'], ['fragmentShader', '#include <color_fragment>', 'diffuseColor.rgb = mix(diffuseColor.rgb * 1.55, hoA, hoK);'],
    ['fragmentShader', '#include <normal_fragment_maps>', 'normal = normalize(vNormal);'],
    // la luz del sol pasa a través de las hojas de afuera
    ['fragmentShader', '#include <aomap_fragment>', `#if NUM_DIR_LIGHTS > 0
      reflectedLight.directDiffuse += diffuseColor.rgb * vec3(1.15, 1.1, .45) * directionalLights[0].color * (.05 + .20 * max(0., dot(-normal, directionalLights[0].direction))) * smoothstep(.45, 1., hoQ) * RECIPROCAL_PI;
    #endif
    reflectedLight.indirectDiffuse *= mix(.7, 1.1, hoQ); reflectedLight.directSpecular *= .5;`],
  ]);
  const base = new THREE.Color(...(D.col as [number, number, number])), Q = new Map<string, {v: number; lod: number; cerca: boolean; m: THREE.Matrix4[]; c: THREE.Color[]}>(), eu = new THREE.Euler(), q4 = new THREE.Quaternion();
  for (const [x, y, z, e, gi, sx = 1, sy = 1, sz = 1] of D.lista as number[][]) {
    const d = Math.hypot(x - ctx.ojo.x, -y - ctx.ojo.z), lod = d < 26 ? 0 : d < 80 ? 1 : 2, va = Math.floor(r() * (lod === 2 ? 2 : 4)), cerca = d < 34, id = va + '_' + lod + cerca, o = Q.get(id) ?? {v: va, lod, cerca, m: [], c: []}; Q.set(id, o);
    const la = D.clase === 'seto' ? 0 : 0.09; eu.set((r() - 0.5) * la, (gi * Math.PI) / 180, (r() - 0.5) * la); o.m.push(new THREE.Matrix4().compose(new THREE.Vector3(x, z, -y), q4.setFromEuler(eu).clone(), new THREE.Vector3(e * sx, e * sy * (D.clase === 'seto' ? 1 : 0.9 + 0.25 * r()), e * sz))); const w = 0.78 + 0.44 * r(), h = r() - 0.4; o.c.push(new THREE.Color(base.r * w * (1 + 0.35 * h), base.g * w * (1 + 0.08 * h), base.b * w));
  }
  for (const o of Q.values()) { const T = planta(D.clase, o.v, o.lod); for (const [ge, ma] of [[T.madera, mad], [T.hojas, hoj]] as const) { if (!ge) continue; const M = new THREE.InstancedMesh(ge, ma, o.m.length); o.m.forEach((m, i) => { M.setMatrixAt(i, m); if (ma === hoj) M.setColorAt(i, o.c[i]); }); M.castShadow = o.cerca; M.receiveShadow = true; M.name = D.clase + '_' + o.lod; g.add(M); } }
  return {objeto: g, actualiza: (t) => { seg.value = t; }};
}

/** mar con rompientes: oleaje de fondo, olas que se levantan y rompen hacia la orilla, lámina de agua que sube y baja por la arena, encaje de espuma y arena mojada.
 *  La altura se calcula igual en el vértice (forma) y en el píxel (brillo). x = a lo largo de la orilla, o = metros hacia mar adentro (la Y de Blender) */
const MAR = `
uniform float mrS;
float mrArena(vec2 q){ return -.075 * max(0., q.y - 5.) + .9 * pow(clamp((abs(q.x) - 9.) / 22., 0., 1.), 1.4) * clamp((9. - q.y) / 8., 0., 1.); }
float mrW(float x){ return mrS / 5.6 + .12 * sin(x * .21 + 1.) + .07 * sin(x * .53 + 2.3) + .012 * sin(x * 1.9); }      // en vueltas: la ola número n llega a la orilla cuando vale n
float mrR(float x, float n){ return max(.28, .82 + .42 * sin(x * .35 + n * 1.9) + .20 * sin(x * 1.1 + n * 3.1) + .06 * sin(x * 3.7 + n * 5.3)); }      // cuánto sube por la arena
vec3 mrLam(float x){ float f = mrW(x), n = floor(f), t = f - n, R = mrR(x, n), Ra = mrR(x, n - 1.), s = t < .34 ? sin(1.5708 * t / .34) : .5 + .5 * cos(3.14159 * (t - .34) / .66), m = t < .34 ? s : 1.; float b = 8.6 + .14 * sin(x * .62 + .8) + .06 * sin(x * 1.7 + mrS * .5) + .025 * sin(x * 4.3 - mrS * .7); return vec3(b - R * s, b - max(R * m, mix(Ra, min(Ra, R), t)), t); }      // borde del agua, borde de lo mojado y momento
vec3 mrRom(vec2 q){ float f = (q.y - 8.6) / 9. + mrW(q.x), n = floor(f + .5), u = f - floor(f), v = .68 + .32 * sin(q.x * .17 + n * 2.4) * cos(q.x * .07 + n), e = (1. - smoothstep(15., 36., q.y)) * smoothstep(8.2, 11.5, q.y), w = mix(.07, .16, smoothstep(14., 26., q.y)), d = u < .5 ? u / .19 : (1. - u) / w; return vec3(.62 * v * e * exp(-d * d), u, n); }
float mrMar(vec2 q, float fw){ float a = .5 * smoothstep(12., 36., q.y), r = 0.; vec2 d[6] = vec2[6](vec2(.12, .99), vec2(-.35, .94), vec2(.52, .85), vec2(-.7, .71), vec2(.9, .43), vec2(-.2, .98)); float L[6] = float[6](21., 12.3, 7.1, 4.3, 2.6, 1.5), h[6] = float[6](.46, .27, .15, .085, .045, .024);
  for (int i = 0; i < 6; i++) { float k = 6.2831853 / L[i], s = sin(k * dot(d[i], q) + mrS * sqrt(9.8 * k) * .8 + float(i) * 1.7); r += h[i] * (1. - smoothstep(.16, .5, fw / L[i])) * (2. * pow(.5 + .5 * s, 1.5) - .85); }
  return r * a + mrRom(q).x * (1. - smoothstep(1., 4., fw)); }
float mrAlto(vec2 q, float fw){ vec3 l = mrLam(q.x); float s = mrArena(q), o = q.y - l.x; return o < 0. ? s + .006 : max(-.27 + mrMar(q, fw), s + .010 + .035 * (1. - exp(-o * 1.5))); }`;
function mar(pe: Pedido, ctx: Ctx): Pieza {
  const D = pe.datos, luz = (D.luz ?? 1) as number, noche = !!D.noche, X: number[] = [], O: number[] = [];
  for (let i = 34; i > 0; i--) X.push(-30 * (900 / 30) ** (i / 34)); for (let x = -30; x < 30.01; x += 0.3) X.push(x), Math.abs(x) < 13 && X.push(x + 0.15); for (let i = 1; i <= 34; i++) X.push(30 * (900 / 30) ** (i / 34));
  for (let o = 6.4; o < 38; o += 0.12) O.push(o); for (let i = 0; i <= 64; i++) O.push(38 * (1300 / 38) ** (i / 64));
  const po = new Float32Array(X.length * O.length * 3), no = new Float32Array(po.length), ix = new Uint32Array((X.length - 1) * (O.length - 1) * 6); let k = 0, n = X.length;
  for (const o of O) for (const x of X) { po[k] = x; po[k + 2] = -o; no[k + 1] = 1; k += 3; }
  k = 0; for (let j = 0; j < O.length - 1; j++) for (let i = 0; i < n - 1; i++) { const a = j * n + i; ix.set([a, a + 1, a + n + 1, a, a + n + 1, a + n], k); k += 6; }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(po, 3)); g.setAttribute('normal', new THREE.BufferAttribute(no, 3)); g.setIndex(new THREE.BufferAttribute(ix, 1));
  const c3 = (a: number[], q = 1) => ({value: new THREE.Vector3(a[0] * q, a[1] * q, a[2] * q)}), seg = {value: 0}, M = ctx.material('mar_js', {color: 0xffffff, roughness: 0.1, metalness: 0}, D.bruma ? {bruma: D.bruma} : {});
  retoca(M, 'mar', {mrS: seg, mrHonda: c3(noche ? [0.012, 0.035, 0.07] : [0.012, 0.085, 0.13]), mrClara: c3([0.11, 0.33, 0.31], noche ? 0.14 : luz), mrSeca: c3([0.6, 0.47, 0.31], luz), mrMoja: c3([0.27, 0.2, 0.13], luz), mrBlanca: c3([0.8, 0.82, 0.82], Math.sqrt(luz)), mrLuna: {value: noche ? 1 : 0}}, [
    ['vertexShader', '#include <common>', 'varying vec2 mrQ;' + MAR],
    ['vertexShader', '#include <begin_vertex>', 'mrQ = vec2(position.x, -position.z); transformed.y = mrAlto(mrQ, 0.);'],
    // la sombra de las palmas rayaba el agua: cada pasada la mira un poco corrida y al sumarlas queda suave
    ['vertexShader', '#include <shadowmap_vertex>', `
#if defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 0
      { float f = fract(mrS * 30. + .003), a = 6.2831853 * fract(f * 7.618), r = .5 * sqrt(fract(f * 23.17)); vDirectionalShadowCoord[0] += directionalShadowMatrix[0] * vec4(r * cos(a), 0., r * sin(a), 0.); }
#endif`],
    ['fragmentShader', '#include <common>', 'varying vec2 mrQ; uniform vec3 mrHonda, mrClara, mrSeca, mrMoja, mrBlanca; uniform float mrLuna; float mrEs = 0., mrO = 0.;' + RUIDO2 + MAR + `
float mrFino(vec2 q, float fw){ return mrAlto(q, fw) + smoothstep(8.4, 11., q.y) * (.030 * r2(q * vec2(1.7, 2.6) + mrS * vec2(.35, .8)) * (1. - smoothstep(.12, .4, fw)) + .010 * r2(q * vec2(5.3, 7.9) - mrS * vec2(.7, -1.1)) * (1. - smoothstep(.04, .14, fw))); }`],
    ['fragmentShader', '#include <color_fragment>', `
      vec3 mrL = mrLam(mrQ.x); if (mrQ.y < mrL.y) discard;
      vec2 mrd = fwidth(mrQ); float mrF = max(mrd.x, mrd.y), mrRu = .10, mrAl = mrAlto(mrQ, mrF), mrP = mrAl - mrArena(mrQ); vec3 mrB = mrRom(mrQ); mrO = mrQ.y - mrL.x;
      float mrK = smoothstep(0., .35, mrQ.y - mrL.y); vec3 mrA = mix(mrSeca, mrMoja, clamp((mrQ.y - 6.4) / 1.6, 0., 1.)) * mix(1., .70, mrK); mrRu = mix(.95, .24, mrK);
      if (mrO > 0.) {
        vec3 w = mix(mrClara, mrHonda, 1. - exp(-mrP * .55)); w += mrClara * .8 * smoothstep(.16, .55, mrB.x);      // la cresta deja pasar la luz
        diffuseColor.rgb = mix(mrA * .92, w, 1. - exp(-max(0., mrP - .01) * 6.)); mrRu = mix(.08, .30, smoothstep(.2, 4., mrF));
        float vaiven = .35 * sin(6.2831853 * mrS / 5.6), roto = 1. - smoothstep(16., 21., mrQ.y + 3. * sin(mrQ.x * .31 + mrB.z * 1.7) + 1.1 * sin(mrQ.x * .83 + mrB.z * 2.9)), cr = mrB.y < .5 ? exp(-mrB.y / .10) : smoothstep(.915, .975, mrB.y), co = 0.;
        co = roto * smoothstep(8.6, 10., mrQ.y) * max(cr * 1.05, .58 * exp(-mrB.y / .38));      // la ola rota y la estela que deja
        co = max(co, (1. - smoothstep(0., 2.6, mrO)) * (1. - smoothstep(9.5, 12., mrQ.y)) * (.30 + .42 * smoothstep(0., .12, mrL.z) * (1. - smoothstep(.2, .95, mrL.z))));      // la lámina que sube y se escurre
        co = max(co, 1.2 * (1. - smoothstep(.02, .05 + .10 * r2(vec2(mrQ.x * 3.1, mrS * .4)), mrO)));      // el borde
        co = max(co, .55 * smoothstep(.30, .62, mrMar(mrQ, mrF)) * smoothstep(24., 40., mrQ.y) * step(.5, r2(mrQ * .09 + mrS * .05)));      // borreguitos mar adentro
        vec2 p = vec2(mrQ.x, mrQ.y + vaiven) + .5 * vec2(r2(mrQ * .9), r2(mrQ * .9 + 9.)); float red = 1. - abs(2. * r2f(p * 1.5) - 1.), fina = 1. - abs(2. * r2f(p * 5.2 + 3.) - 1.), z = .62 * red + .38 * fina;
        float es = mix(smoothstep(1.02 - co, 1.16 - co, z * 1.02), co * .55, smoothstep(.08, .45, mrF)); es = clamp(es, 0., 1.); mrEs = es;
        diffuseColor.rgb = mix(diffuseColor.rgb, mrBlanca * (.86 + .14 * fina), es * .94); mrRu = mix(mrRu, .85, es);
      } else diffuseColor.rgb = mrA;`],
    ['fragmentShader', '#include <shadowmap_pars_fragment>', '#define getShadow(a, b, c, d, e, f) mix(mrO > 0. ? .58 : 0., 1., getShadow(a, b, c, d, e, f))'],      // el agua recibe la sombra a medias
    ['fragmentShader', '#include <roughnessmap_fragment>', 'roughnessFactor = mrRu;'],
    ['fragmentShader', '#include <normal_fragment_maps>', `{ float e = max(.03, mrF * .7), h0 = mrFino(mrQ, mrF); vec3 m = vec3(-(mrFino(mrQ + vec2(e, 0.), mrF) - h0) / e, 1., (mrFino(mrQ + vec2(0., e), mrF) - h0) / e); m.xz = clamp(m.xz, -2.5, 2.5);
      vec3 v = cameraPosition - tvW; m.xz += normalize(v.xz) * .16 * smoothstep(.3, 5., mrF); normal = normalize((viewMatrix * vec4(normalize(m), 0.)).xyz); }`],
    ['fragmentShader', '#include <emissivemap_fragment>', `if (mrLuna > .5) {      // de noche: camino de luna sobre el agua y espuma apenas azulada
      vec3 v = normalize(cameraPosition - tvW), l = normalize(vec3(.16, .30, -1.)), n = normalize((vec4(normal, 0.) * viewMatrix).xyz); float b = max(0., dot(n, normalize(v + l))), an = mix(260., 60., smoothstep(.2, 4., mrF)), ag = step(0., mrO) * (1. - mrEs);
      totalEmissiveRadiance += vec3(.62, .76, 1.) * (ag * (.55 * pow(b, an) + .05 * pow(b, 14.)) + .045 * mrEs) + vec3(.004, .010, .022) * ag; }`],
  ]);
  const o = new THREE.Mesh(g, M); o.name = 'mar_js'; o.frustumCulled = false; o.receiveShadow = true; return {objeto: o, actualiza: (t) => { seg.value = t; }};
}

const TIPOS: Record<string, (p: Pedido, ctx: Ctx) => Pieza> = {ciudad, plantas, mar};

export function naturaleza(pedidos: Pedido[], ctx: Ctx): {grupo: THREE.Group; actualiza: (seg: number) => void; suelta: () => void} {
  const grupo = new THREE.Group(), P = pedidos.map((p) => {
    const hace = TIPOS[p.tipo]; if (!hace) throw new Error('naturaleza: no sé hacer «' + p.tipo + '»');
    const q = hace(p, ctx), o = new THREE.Group(); o.name = 'nat_' + p.tipo; o.position.set(p.pos[0], p.pos[2], -p.pos[1]); o.rotation.y = THREE.MathUtils.degToRad(p.giro); o.scale.setScalar(p.escala); o.add(q.objeto); grupo.add(o); return {p, q, o};
  });
  return {
    grupo,
    actualiza: (seg) => { for (const {p, q, o} of P) { if (p.vis) o.visible = !!p.vis[Math.max(0, Math.min(p.vis.length - 1, Math.round(seg * ctx.fps) + 1 - ctx.f0))]; q.actualiza?.(seg); } },
    suelta: () => { grupo.traverse((o) => { if (o instanceof THREE.Mesh) { o.geometry.dispose(); for (const m of [o.material].flat()) m.dispose(); } }); grupo.removeFromParent(); },
  };
}
