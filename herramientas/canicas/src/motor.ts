// Dibuja con Three.js los cuadros que saca exporta.c. detalle=1: versión con más detalles; detalle=0: lo mismo que dibuja el motor actual.
import * as THREE from 'three';
import {FullScreenQuad} from 'three/examples/jsm/postprocessing/Pass.js';
import {BASE} from './base';

let W = 1080, H = 1920; const MAXP = 5200, MAXB = 64, ESF = 512;
const halton = (i: number, b: number) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
const G3 = THREE.GLSL3;
const U: Record<string, THREE.IUniform> = {
  c: {value: new Float32Array(112)}, uSem: {value: 0}, uOjo: {value: new THREE.Vector3()}, uL: {value: new THREE.Vector3()}, uVP: {value: new THREE.Matrix4()}, uMS: {value: new THREE.Matrix4()}, tS: {value: null}, tE: {value: null}, tG: {value: null}, tR: {value: null},
  uGmin: {value: new THREE.Vector3()}, uGtam: {value: new THREE.Vector3()}, uEsp: {value: 0}, uPase: {value: 0}, uGiro: {value: 0}, uTex: {value: new THREE.Vector2(W, H)}, uSub: {value: 0}, uCorte: {value: 0}, uMR: {value: new THREE.Matrix4()},
};
/** Tamaño del dibujo; hay que llamarla antes de crear el Motor. */
export const tamano = (w: number, h: number) => { W = w; H = h; U.uTex.value.set(w, h); };
const RUI = `
float tvh(vec3 p){ p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float tvn(vec3 p){ vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(mix(tvh(i), tvh(i + vec3(1,0,0)), f.x), mix(tvh(i + vec3(0,1,0)), tvh(i + vec3(1,1,0)), f.x), f.y), mix(mix(tvh(i + vec3(0,0,1)), tvh(i + vec3(1,0,1)), f.x), mix(tvh(i + vec3(0,1,1)), tvh(i + vec3(1,1,1)), f.x), f.y), f.z); }`;
// luz común a piezas, piso, pasto y canicas: sol frío con sombra, ambiente del motor actual y la luz de los focos repartida en una rejilla
const LUZ = `
uniform vec3 uOjo, uL, uGmin, uGtam; uniform mat4 uMS, uMR; uniform highp sampler2D tS; uniform samplerCube tE; uniform mediump sampler3D tG; uniform sampler2D tR; uniform float uEsp, uPase, uGiro, uCorte; uniform vec2 uTex;
vec3 rel(vec3 n, float h, float k){ vec3 sx = dFdx(P), sy = dFdy(P), r1 = cross(sy, n), r2 = cross(n, sx); float de = dot(sx, r1); vec3 g = sign(de) * (dFdx(h) * r1 + dFdy(h) * r2); return normalize(abs(de) * n - k * g); }
float ruidoP(){ return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))) + uGiro); }
float sombra(vec3 p, vec3 n){ vec4 q = uMS * vec4(p + n * .02, 1.); q.xyz = q.xyz * .5 + .5; if (any(lessThan(q.xy, vec2(.002))) || any(greaterThan(q.xy, vec2(.998)))) return 1.; float s = 0., g = 6.2831853 * ruidoP(); for (int i = 0; i < 4; i++) { float a = g + float(i) * 1.5708, r = (float(i) + .5) * .00018; s += texture(tS, q.xy + r * vec2(cos(a), sin(a))).r > q.z - .0006 ? .25 : 0.; } return s; }
vec3 foquitos(vec3 p, vec3 n){
#ifdef DETALLE
  vec3 q = (p + n * .55 - uGmin) / uGtam; vec3 b = smoothstep(vec3(0.), vec3(.05), q) * smoothstep(vec3(1.), vec3(.95), q); return texture(tG, q).rgb * b.x * b.y * b.z;
#else
  return vec3(0.);
#endif
}
float lejos_ = 0.;
vec3 ent(vec3 r, float ru){ if (lejos_ > .5) return mix(vec3(c[59], c[60], c[61]), vec3(c[56], c[57], c[58]), .5 + .5 * r.y) * 1.5; return textureLod(tE, vec3(-r.x, r.yz), sqrt(ru) * 7.).rgb; }
// a.rgb = color; devuelve luz y en w la parte ambiental (la única que apaga la oclusión)
vec4 ilumina(vec3 p, vec3 n, vec3 ng, vec3 alb, float ru, float F0, float metal, float em){
  vec3 V = normalize(uOjo - p); float nl = max(dot(n, uL), 0.), sh = nl > 0. ? sombra(p, ng) : 0., nv = max(dot(n, V), 0.), f5 = pow(1. - nv, 5.);
  vec3 amb = mix(vec3(c[62], c[63], c[64]), vec3(c[65], c[66], c[67]), n.y * .5 + .5) * (NOCHE ? 1.5 : .72), foc = foquitos(p, n);
  vec3 A = alb * (amb + foc) * (1. - metal), D = alb * (NOCHE ? vec3(.62, .72, 1.) : vec3(1.8, 1.67, 1.48)) * nl * sh * (1. - metal);
  vec3 hf = normalize(uL + V); float e = mix(420., 14., sqrt(ru)); D += vec3(1., .97, .92) * pow(max(dot(n, hf), 0.), e) * mix(1.5, .12, sqrt(ru)) * sh * mix(vec3(1.), alb, metal);
#ifndef SIN_ESPEJO
  vec3 F = mix(vec3(F0), alb, metal); F += (1. - F) * f5 * .7 * (1. - .6 * ru); vec3 R = ent(reflect(-V, n), ru); vec3 E = R * F; D *= 1. - F * (1. - metal);
#else
  vec3 E = alb * metal * amb * 2.;
#endif
  vec3 G = em * mix(alb, vec3(1., .95, .8), NOCHE ? .12 : .35) * (NOCHE ? 1.6 : .95);
#ifdef DETALLE
  G *= .95 + .35 * em;
#endif
  vec3 t = A + D + E + G; float w = dot(A + E * .5, vec3(.33)) / max(1e-4, dot(t, vec3(.33))); return vec4(t, clamp(w, 0., 1.)); }
void bruma(inout vec4 k, vec3 p, float a, float b, vec3 d){ float q = ss(a, b, length(p.xz - vec2(c[7], c[9]))); if (q > 0.) k = mix(k, vec4(mix(vec3(c[56], c[57], c[58]), vec3(c[59], c[60], c[61]), ss(0., 1.05, uPase < .5 ? 1. - gl_FragCoord.y / uTex.y : .6)), 0.), q); }
`;
const FR = (cuerpo: string, extra = '') => `precision highp float; precision highp int; ${extra}\n${BASE}${RUI}\nin vec3 P; out vec4 sale;\n${LUZ}\n${cuerpo}`;
const PEGA = `if (uPase > 1.5 && P.y < uCorte) discard;`;

// caja con cantos redondeados de verdad: el radio no se estira con la pieza
function cajaRedonda(k: number) {
  const p: number[] = [], n: number[] = [], id: number[] = [], m = 2 * k + 2;
  const eje = Array.from({length: m}, (_, i) => (i <= k ? [-1, -1 + i / Math.max(k, 1)] : [1, (i - k - 1) / Math.max(k, 1)])) as [number, number][];
  for (let f = 0; f < 6; f++) { const a = f >> 1, s = f & 1 ? 1 : -1, b = (a + 1) % 3, c = (a + 2) % 3, o = p.length / 3;
    for (let j = 0; j < m; j++) for (let i = 0; i < m; i++) { const q = [0, 0, 0], v = [0, 0, 0]; q[a] = s; v[a] = 1 * s; q[b] = eje[i][0]; q[c] = eje[j][0]; v[b] = k ? Math.tan(eje[i][1] * Math.PI / 4) : 0; v[c] = k ? Math.tan(eje[j][1] * Math.PI / 4) : 0; const l = Math.hypot(...v); p.push(...q); n.push(...v.map((x) => x / l)); }
    for (let j = 0; j < m - 1; j++) for (let i = 0; i < m - 1; i++) { const x = o + j * m + i, t = s > 0 ? [x, x + 1, x + m, x + 1, x + m + 1, x + m] : [x, x + m, x + 1, x + 1, x + m, x + m + 1]; id.push(...t); } }
  const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(n, 3)); g.setIndex(id); return g;
}
const VPIEZA = (recta: boolean) => `precision highp float; precision highp int; ${BASE}
in vec4 i0, i1, i2, i3; uniform mat4 uVP; out vec3 P, N, vL, vH; flat out vec4 vC; flat out vec3 vX; flat out float vId;
vec3 gira(vec4 q, vec3 v){ return v + 2. * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
void main(){ vec3 h = i2.xyz, r = vec3(${recta ? '0.' : 'min(.04, .8 * min(h.x, min(h.y, h.z)))'}); vec3 l = position * (h - r) + normal * r; vL = l; vH = h; P = i0.xyz + gira(i1, l); N = gira(i1, normal); vC = vec4(i3.rgb, i0.w); vX = vec3(i2.w, i3.w, 0.); vId = floor(dot(i3.rgb, vec3(91., 57., 33.)) * 7. + dot(h, vec3(131., 71., 37.)) * 5.); gl_Position = uVP * vec4(P, 1.); }`;
const FPIEZA = `in vec3 N, vL, vH; flat in vec4 vC; flat in vec3 vX; flat in float vId;
void main(){ T = c[3]; ${PEGA} if (uPase > .5 && uPase < 1.5 && max(vH.x, max(vH.y, vH.z)) < .2 && length(P - uOjo) < 1.) discard; vec3 n = normalize(N), ng = n, alb = vC.rgb; lejos_ = mod(vX.y, 2.); float gl0 = vX.x, em = vC.a, ru = mix(.42, .12, smoothstep(.02, .10, gl0)), F0 = max(.035, gl0), metal = 0.;
#ifdef DETALLE
  float dist = length(uOjo - P), cer = 1. - ss(9., 26., dist); vec3 aH = abs(vL) / vH; float mx = max(alb.r, max(alb.g, alb.b)), mn = min(alb.r, min(alb.g, alb.b)), sat = (mx - mn) / max(mx, 1e-3);
  // cara: a qué lado mira y sus medidas
  vec2 u, hh; if (aH.x > aH.y && aH.x > aH.z) { u = vL.yz; hh = vH.yz; } else if (aH.y > aH.z) { u = vL.xz; hh = vH.xz; } else { u = vL.xy; hh = vH.xy; } float me = min(hh.x, hh.y); vec2 bo = hh - abs(u); float bd = min(bo.x, bo.y);
  vec3 s = vL + vId * 1.7; bool made = alb.r > alb.g * 1.35 && alb.g > alb.b * 1.25 && mx < .42 && em < .3 && gl0 < .2; metal = gl0 >= .28 ? .85 : 0.;
  float gr = 0.; if (made) { vec3 q = vH.x > vH.y && vH.x > vH.z ? s : vH.y > vH.z ? s.yxz : s.zxy; float g1 = tvn(vec3(q.x * 1.6, q.yz * 24.)), g2 = tvn(vec3(q.x * 5., q.yz * 70.)); gr = g1 * .7 + g2 * .3; alb *= .66 + .62 * gr; ru = .5; F0 = .04; }
  else if (metal > 0.) { float g = tvn(vec3(s.x * 5., s.yz * 90.)); ru = .10 + .16 * g; if (alb.r > alb.b * 2.2) { alb = mix(alb, vec3(dot(alb, vec3(.33))), .45) * .75; metal = .55; } }
  else if (em < .55) { float g = tvn(s * 7.) * .6 + tvn(s * 23.) * .4; alb *= .90 + .20 * g; ru *= .75 + .6 * g; F0 = max(F0, .055); }
  float alto = gr * .010 * cer;
  // tapa con moldura hundida, filete claro y tornillos en las piezas grandes
  if (me > .13 && !made && em < .75 && metal < .5 && vX.y < 1.5) { float w = min(.055, me * .22), d1 = abs(bd - w * 1.7) / (w * .22), f = 1. - ss(.6, 1.4, d1); alto -= .010 * f * cer; alb = mix(alb, alb * .45, f * .75 * cer); float d2 = abs(bd - w * 2.5) / (w * .28), z = 1. - ss(.7, 1.2, d2); alb = mix(alb, mix(alb, vec3(1., .93, .78), .55), z * cer * step(.18, me));
    if (me > .17) { vec2 t = bo - w * 3.9; float e = length(t) / (w * .62); if (e < 1.) { alto += .012 * (1. - e * e) * cer; metal = .9; ru = .18; alb = mix(vec3(.80, .62, .34), vec3(.12), step(abs(t.x + t.y), w * .10)); em *= .2; } } }
  // desgaste en los cantos: se ve un poco de brillo claro donde la pieza se roza
  float canto = 1. - ss(.012, .040, bd); alb = mix(alb, mix(alb, vec3(.95, .90, .82), .35), canto * ss(.50, .72, tvn(s * 11.)) * cer * (1. - metal));
  if (alto != 0. || gr > 0.) n = rel(n, alto, 1.);
  if (em > .3 && me < .16) { float ce = dot(normalize(uOjo - P), ng); alb = mix(alb, vec3(1., .94, .80), .30 * ce * ce); em *= .65 + .6 * ce; }
#endif
  sale = ilumina(P, n, ng, alb, ru, F0, metal, em); if (mod(vX.y, 2.) > .5) bruma(sale, P, c[14], c[15], P - uOjo); }`;
const FPISO = `
// relieve del piso calculado con dos puntos vecinos: sin los bloquecitos de las derivadas de pantalla
float piedrita(vec3 p){ vec2 q = p.xz * 5.5, i = floor(q); float h = tvh(vec3(i, 7.)); if (h < .62) return 0.; vec2 o = vec2(tvh(vec3(i, 8.)), tvh(vec3(i, 9.))) * .5 + .25; float ra = .07 + .16 * fract(h * 37.), d = length((fract(q) - o) * vec2(1., .75 + .5 * fract(h * 91.))) / ra; return max(0., 1. - d * d) * ra; }
float alt(vec3 p, int m){ if (m == 4) return .008 * tvn(p * 37.) + .006 * tvn(p * 13.); if (m == 6) { return .0022 * tvn(p * 55.) + .010 * tvn(p * vec3(3., 1., 11.)) + .10 * piedrita(p); } if (m == 2) { vec2 q = p.xz; return .035 * (tvn(vec3(q * 3.1 + T * .35, T * .6)) + .5 * tvn(vec3(q * 7.3 - T * .5, T * .9)) + .22 * tvn(vec3(q * 17., T * 1.4))); } return 0.; }
void main(){ T = c[3]; if (uPase > 1.5) discard; vec3 n = vec3(0., 1., 0.), alb = piso(P); int m = mat_ == 7 ? 1 : mat_; float ru = .45, F0 = .02, em = 0., d = length(uOjo - P), an = length(fwidth(P.xz));
#ifdef DETALLE
  float cer = 1. - ss(.010, .06, an), h = 0., L = dot(alb, vec3(.33)); 
  if (m == 4) { float g = tvn(P * 9.), g2 = tvn(P * 37.); alb *= .72 + .36 * g + .22 * g2; h = .012 * ss(.02, .16, L); ru = .30 + .3 * g; F0 = .035; }
  else if (m == 3) { h = .02 * ss(.02, .12, L); ru = .22; F0 = .045; }
  else if (m == 6) { float g = tvn(P * 6.), g2 = tvn(P * 55.), pi = piedrita(P); alb *= .74 + .26 * g + .34 * g2; alb = mix(alb, vec3(.30, .25, .22), .6 * smoothstep(.0, .03, pi)); ru = .75; F0 = .02; }
  else if (m == 2) { vec2 q = P.xz; ru = .02; F0 = .10; float ca = pow(1. - abs(2. * tvn(vec3(q * 2.7 + tvn(vec3(q * 1.7, T * .4)), T * .35)) - 1.), 7.); alb = alb * .72 + vec3(.25, .60, .72) * ca * .55; cer = 1. - ss(.03, .12, an); }
  else if (m == 1) { alb *= .55 + .5 * tvn(P * 13.); ru = .9; F0 = .01; }
  else if (m == 5) { em = 1.2; }
  else { alb *= .88 + .22 * tvn(P * 8.); ru = .25; F0 = .045; }
  if (m == 2 || m == 4 || m == 6) { float e = max(.006, an * .5), h0 = alt(P, m); n = normalize(vec3((h0 - alt(P + vec3(e, 0., 0.), m)) / e * cer, 1., (h0 - alt(P + vec3(0., 0., e), m)) / e * cer)); } if (h != 0.) n = rel(n, h * cer, .6);
#else
  if (m == 2) F0 = .03;
#endif
  sale = ilumina(P, n, vec3(0., 1., 0.), alb, ru, 0., 0., em);
  if (uEsp > .5) { vec3 V = normalize(uOjo - P); float F = F0 + (1. - F0) * pow(1. - max(dot(n, V), 0.), 5.) * .7 * (1. - .75 * ru); vec4 q = uMR * vec4(P, 1.); vec2 uv = q.xy / q.w * .5 + .5 + n.xz * .10; vec3 R = textureLod(tR, uv, ru * 6.5).rgb; sale.rgb = mix(sale.rgb, R, F); }
  bruma(sale, P, c[16], c[17], P - uOjo); }`;
const VPASTO = (mundo: string) => `precision highp float; precision highp int; ${BASE}${RUI}${mundo}
uniform mat4 uVP; uniform vec3 uOjo; out vec3 P, vCol; out float vA; flat out vec3 vN;
void main(){ T = c[3]; vec2 g = position.xy, b0 = floor(vec2(c[7], c[9]) / .1) * .1; vec2 z = floor((b0 + g) / .1 + .5); float h1 = tvh(vec3(z, 1.)), h2 = tvh(vec3(z, 2.)), h3 = tvh(vec3(z, 3.)); vec3 p = vec3((z + vec2(h1, h2) * .95) * .1, 0.).xzy; vec3 k = piso(p); float r = length(p.xz), lj = 1. - ss(11.5, 15.5, length(p.xz - vec2(c[7], c[9])));
  float al = mat_ == 1 ? (.07 + .10 * h3) * lj : 0.; float an = h1 * 6.283 + h3, t = position.z, la = float(gl_VertexID % 7); vec2 d = vec2(cos(an), sin(an)); float vi = .35 * sin(T * 1.7 + p.x * .9 + p.z * .7) * .12; float lado = la < .5 ? -1. : la < 1.5 ? 1. : la < 2.5 ? -.8 : la < 3.5 ? .8 : la < 4.5 ? -.5 : la < 5.5 ? .5 : 0.;
  p.xz += d.yx * vec2(-1., 1.) * lado * .011 * (al > 0. ? 1. : 0.) + (d * (.35 + .3 * h2) + vi) * al * t * t; p.y += al * t; P = p; vA = t; vCol = k * mix(vec3(.55, .6, .5), vec3(1.5, 1.75, 1.05), t) * (.75 + .5 * h2); vN = normalize(vec3(d.x * .35, 1., d.y * .35)); gl_Position = al > 0. ? uVP * vec4(p, 1.) : vec4(2., 2., 2., 1.); }`;
const FPASTO = `in vec3 vCol; in float vA; flat in vec3 vN; void main(){ T = c[3]; if (uPase > .5) discard; sale = ilumina(P, vN, vec3(0., 1., 0.), vCol, .6, .02, 0., 0.); }`;
const VBOLA = `precision highp float; precision highp int; ${BASE}
in vec4 i0, i1; in float i2; uniform mat4 uVP; uniform float uPase; out vec3 P, N; flat out vec3 vC, vO; flat out float vR, vK; void main(){ vO = i0.xyz; vR = i0.w; vC = i1.rgb; vK = i2; N = position; P = vO + position * vR; gl_Position = uVP * vec4(P, 1.); if (uPase > .5 && uPase < 1.5 && vK < .5) gl_Position = vec4(2., 2., 2., 1.); }`;
const FBOLA = `in vec3 N; flat in vec3 vC, vO; flat in float vR, vK; void main(){ T = c[3]; ${PEGA} vec3 n = normalize(N), V = normalize(uOjo - P), R = reflect(-V, n); float f5 = pow(1. - max(dot(n, V), 0.), 5.); vec3 k;
  vec3 r2 = normalize(R * 6. + (P - vO)); vec3 luzE = vec3(1., .96, .9) * 3.2 * ss(.955, .975, dot(R, uL)); vec3 l2 = normalize(vec3(-uL.x - .3, .45, -uL.z + .4)); luzE += vec3(.8, .92, 1.) * 1.3 * ss(.96, .98, dot(R, l2));
#ifdef DETALLE
  if (vK < .5) { // la canica principal: metal dorado pulido con una capa de laca
    // si el cuadro trae giro, la canica lleva un cinturón grabado y seis esmaltes: así se ve que rueda
    vec4 q = vec4(c[70], c[71], c[72], c[73]); float gr = 0., es = 0.; if (dot(q, q) > .5) { vec3 o = n + 2. * cross(-q.xyz, cross(-q.xyz, n) + q.w * n); float an = fwidth(o.y) + .004;
      gr = 1. - ss(.012, .012 + an, abs(abs(o.y) - .30)); float a6 = 6.2831853 / 6., a = atan(o.z, o.x), b = (fract(a / a6) - .5) * a6; vec2 z = vec2(b * sqrt(1. - o.y * o.y), o.y); float d = length(z); es = 1. - ss(.145, .145 + an, d); gr = max(gr, (1. - ss(.02, .02 + an, abs(d - .165))));
      vec2 w = vec2(mod(atan(o.z, o.x) + 3.14159, .5236) - .2618, 0.); gr = max(gr, (1. - ss(.010, .010 + an, abs(w.x) * length(o.xz))) * step(.42, abs(o.y)) * step(abs(o.y), .93) * .8); }
    vec3 e = ent(r2, .0) + luzE, m = ent(r2, .05); vec3 oro = vec3(1.9, 1.02, .20); k = (e * .8 + m * .2) * mix(oro, vec3(1.1), f5) + oro * (.035 + .05 * max(0., n.y)); k = mix(k, e, .04 + .4 * f5);
    k *= 1. - .72 * gr; vec3 esm = vec3(.72, .03, .06) * (.55 + .6 * max(0., dot(n, uL)) + foquitos(vO, n) * .5) + e * (.05 + .6 * f5); k = mix(k, esm, es); }
  else if (vK > 1.5) { // la del bajo: metal pesado y oscuro, con dos aros grabados
    float o = abs(n.y), an = fwidth(n.y) + .004, gr = 1. - ss(.022, .022 + an, abs(o - .34)); vec3 e = ent(r2, .02) + luzE, m = ent(r2, .22), b = vC * 1.15; k = (e * .65 + m * .5) * mix(b, vec3(1.), .10 + .8 * f5) + b * (.10 + .35 * max(0., dot(n, uL))) + b * foquitos(vO, n) * .35; k = mix(k, vec3(1.3, .85, .30) * (e * .7 + .15), gr); }
  else { // las demás: vidrio de color con una cinta torcida dentro
    vec3 q = refract(-V, n, 1. / 1.5); float lo = 2. * vR * max(0., -dot(q, n)); vec3 s = P + q * lo; vec3 n2 = normalize(vO - s), sal = refract(q, n2, 1.5); if (dot(sal, sal) < .1) sal = reflect(q, n2); vec3 atr = ent(sal, .01), tin = vC / max(vC.r, max(vC.g, vC.b)); vec3 abso = pow(max(tin, vec3(.04)), vec3(.35 + 1.1 * lo / (2. * vR)));
    k = atr * abso * 1.25; float dv = 0.; for (int i = 0; i < 14; i++) { vec3 x = (P + q * lo * (float(i) + .5) / 14. - vO) / vR; float a = x.y * 3.2 + T * 1.4 + vO.x; vec2 u = mat2(cos(a), -sin(a), sin(a), cos(a)) * x.xz; float w = exp(-u.x * u.x * 90.) * ss(.74, .55, length(x)) + .7 * exp(-u.y * u.y * 220.) * ss(.7, .4, length(x)); dv += w * .22; } dv = min(dv, 1.);
    vec3 ci = mix(vec3(1.), tin, .35); vec3 lz = vec3(.35, .40, .55) + foquitos(vO, n) + .5 * max(0., dot(n, uL)); k = mix(k, ci * lz, dv * .85) + tin * foquitos(vO, -n) * .35; float F = .05 + .95 * f5; k = mix(k, ent(r2, .0), F) + luzE * .55; }
#else
  k = (ent(R, 0.) + luzE) * mix(vC, vec3(1.), f5);
#endif
  sale = vec4(min(k, vec3(9.)), 0.); }`;

export type Opc = {muestras: number; detalle: number; base: string; mundo: string};
let gl: THREE.WebGLRenderer | null = null;
export class Motor {
  o: Opc; esc = new THREE.Scene(); cieloE = new THREE.Scene(); cam = new THREE.Camera(); piezas: THREE.InstancedBufferGeometry[] = []; sombraE = new THREE.Scene(); bolas!: THREE.InstancedBufferGeometry; pasto?: THREE.Mesh; pisoM!: THREE.Mesh;
  at: THREE.InterleavedBuffer; bAt: THREE.InstancedBufferAttribute[]; col: THREE.WebGLRenderTarget; suma: THREE.WebGLRenderTarget; rs: THREE.WebGLRenderTarget; refl: THREE.WebGLRenderTarget; cubo: THREE.WebGLCubeRenderTarget; brillo: THREE.WebGLRenderTarget[] = [];
  acum: FullScreenQuad; fin: FullScreenQuad; baja: FullScreenQuad; sube: FullScreenQuad; rej: THREE.Data3DTexture; cieloM: THREE.RawShaderMaterial;
  constructor(lienzo: HTMLCanvasElement, o: Opc) {
    this.o = o; const D = o.detalle ? '#define DETALLE\n' : '';
    gl ??= new THREE.WebGLRenderer({canvas: lienzo, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'}); const g = gl; g.setPixelRatio(1); g.setSize(W, H, false); g.autoClear = false; g.toneMapping = THREE.NoToneMapping; g.outputColorSpace = THREE.LinearSRGBColorSpace;
    g.debug.onShaderError = (x, p, v, f) => { throw new Error('shader: ' + x.getShaderInfoLog(v) + x.getShaderInfoLog(f) + x.getProgramInfoLog(p)); };
    const HF = THREE.HalfFloatType, rt = (w: number, h: number, q: object = {}) => new THREE.WebGLRenderTarget(w, h, {type: HF, depthBuffer: false, ...q});
    this.col = rt(W, H, {depthBuffer: true, depthTexture: new THREE.DepthTexture(W, H, THREE.UnsignedIntType)}); this.suma = rt(W, H, {type: THREE.FloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter});
    this.refl = rt(W / 2, H / 2, {depthBuffer: true, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter}); const S = o.detalle ? 4096 : 2048; this.rs = rt(S, S, {type: THREE.UnsignedByteType, depthBuffer: true, depthTexture: new THREE.DepthTexture(S, S, THREE.UnsignedIntType)});
    this.cubo = new THREE.WebGLCubeRenderTarget(ESF, {type: HF, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter});
    for (let i = 1; i <= 6; i++) this.brillo.push(rt(W >> i, H >> i));
    this.rej = new THREE.Data3DTexture(new Float32Array(56 * 28 * 56 * 4), 56, 28, 56); this.rej.type = THREE.FloatType; this.rej.format = THREE.RGBAFormat; this.rej.minFilter = this.rej.magFilter = THREE.LinearFilter; g.getContext().getExtension('OES_texture_float_linear');
    U.tS.value = this.rs.depthTexture; U.tE.value = this.cubo.texture; U.tG.value = this.rej; U.tR.value = this.refl.texture;
    const mat = (v: string, f: string, q: object = {}) => new THREE.RawShaderMaterial({glslVersion: G3, uniforms: U, vertexShader: D + v, fragmentShader: D + f, ...q});
    // piezas
    this.at = new THREE.InstancedInterleavedBuffer(new Float32Array(MAXP * 16), 16, 1); this.at.setUsage(THREE.DynamicDrawUsage);
    const pg = cajaRedonda(o.detalle ? 2 : 0); for (let i = 0; i < 4; i++) pg.setAttribute('i' + i, new THREE.InterleavedBufferAttribute(this.at, 4, i * 4)); this.piezas.push(pg);
    const VP = `in vec3 position, normal;\n` + VPIEZA(!o.detalle), malla = (G: THREE.BufferGeometry, M: THREE.Material, e = this.esc) => { const m = new THREE.Mesh(G, M); m.frustumCulled = false; e.add(m); return m; };
    malla(pg, mat(VP, FR(FPIEZA))); malla(pg, mat(VP, 'precision highp float; out vec4 s; void main(){ s = vec4(1.); }'), this.sombraE);
    // piso
    const pz = new THREE.PlaneGeometry(3000, 3000); pz.rotateX(-Math.PI / 2); this.pisoM = malla(pz, mat(`precision highp float; in vec3 position; uniform mat4 uVP; uniform float c[112]; out vec3 P; void main(){ P = position + vec3(c[7], c[23], c[9]); gl_Position = uVP * vec4(P, 1.); }`, FR(o.mundo + '\n' + FPISO)));
    // canicas
    const bg = new THREE.InstancedBufferGeometry(), es = new THREE.SphereGeometry(1, 64, 40); bg.setIndex(es.index); bg.setAttribute('position', es.attributes.position); this.bAt = [new THREE.InstancedBufferAttribute(new Float32Array(MAXB * 4), 4), new THREE.InstancedBufferAttribute(new Float32Array(MAXB * 4), 4), new THREE.InstancedBufferAttribute(new Float32Array(MAXB), 1)]; this.bAt.forEach((a, i) => bg.setAttribute('i' + i, a)); this.bolas = bg;
    malla(bg, mat('in vec3 position;\n' + VBOLA, FR(FBOLA))); malla(bg, mat('in vec3 position;\n' + VBOLA, 'precision highp float; out vec4 s; void main(){ s = vec4(1.); }'), this.sombraE);
    // pasto: solo con más detalles
    if (o.detalle) { const n = 300, m = n * n, p = new Float32Array(m * 21), id = new Uint32Array(m * 15), al = [0, 0, .4, .4, .75, .75, 1]; for (let i = 0; i < m; i++) { const x = ((i % n) - n / 2) * .1, z = (Math.floor(i / n) - n / 2) * .1; for (let j = 0; j < 7; j++) p.set([x, z, al[j]], (i * 7 + j) * 3); id.set([0, 1, 2, 1, 3, 2, 2, 3, 4, 3, 5, 4, 4, 5, 6].map((q) => q + i * 7), i * 15); } const pa = new THREE.BufferGeometry(); pa.setAttribute('position', new THREE.BufferAttribute(p, 3)); pa.setIndex(new THREE.BufferAttribute(id, 1)); this.pasto = malla(pa, mat('in vec3 position;\n' + VPASTO(o.mundo), FR(FPASTO), {side: THREE.DoubleSide})); }
    // cielo: un triángulo grande al fondo
    const tri = new THREE.BufferGeometry(); tri.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)); this.cieloM = new THREE.RawShaderMaterial({glslVersion: G3, uniforms: {...U, inv: {value: new THREE.Matrix4()}}, depthWrite: false, depthFunc: THREE.LessEqualDepth, vertexShader: `in vec3 position; out vec2 u; void main(){ u = position.xy; gl_Position = vec4(position.xy, 1., 1.); }`, fragmentShader: `${D}precision highp float; precision highp int; ${BASE}${RUI}${o.mundo}
 in vec2 u; out vec4 sale; uniform mat4 inv; uniform float uPase; void main(){ T = c[3]; vec4 a = inv * vec4(u, -1., 1.), b = inv * vec4(u, 1., 1.); vec3 d = normalize(b.xyz / b.w - a.xyz / a.w), k = cielo(d); if (uPase > .5) { vec3 e = NOCHE ? mix(vec3(.10, .10, .30), vec3(.55, .60, 1.), ss(.2, .95, d.y * .5 + .5)) : mix(vec3(c[59], c[60], c[61]) * .9, mix(vec3(c[56], c[57], c[58]), vec3(1.), .35), ss(0., .75, d.y * .5 + .5)); k = mix(e, k, ${o.detalle ? '(uPase < 1.5 ? .7 : .3)' : '0.'}); } sale = vec4(k, 0.); }`}); const cm = malla(tri, this.cieloM); cm.renderOrder = 9;
    const Q = (f: string, u: Record<string, THREE.IUniform>, q: object = {}) => new FullScreenQuad(new THREE.RawShaderMaterial({glslVersion: G3, depthTest: false, depthWrite: false, uniforms: u, vertexShader: 'in vec3 position; in vec2 uv; out vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: D + 'precision highp float; in vec2 u; out vec4 s; uniform sampler2D a, b, z; ' + f, ...q})), v = (x: unknown = null) => ({value: x}) as THREE.IUniform;
    const SUMA = {transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor};
    this.acum = Q(`uniform float peso, giro; uniform mat4 inv; uniform vec2 pr; vec3 V(vec2 q){ vec4 p = inv * vec4(vec3(q, texture(z, q).r) * 2. - 1., 1.); return p.xyz / p.w; }
      void main(){ vec4 k = texture(a, u); vec3 p = V(u); float ao = 1.; if (k.a > .01 && p.z > -60.) { vec2 e = 1. / vec2(${W}., ${H}.); vec3 A = V(u + vec2(e.x, 0.)) - p, B = p - V(u - vec2(e.x, 0.)), C = V(u + vec2(0., e.y)) - p, L = p - V(u - vec2(0., e.y)), n = normalize(cross(abs(A.z) < abs(B.z) ? A : B, abs(C.z) < abs(L.z) ? C : L)); float r = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) + giro, oc = 0.;
        for (int i = 0; i < 6; i++) { float t = 6.2831853 * (r + float(i) * .381966), d = .8 * (float(i) + fract(r * 7.)) / 6.; vec3 q = V(u + vec2(cos(t), sin(t)) * d * pr / max(.2, -p.z)) - p; float l = length(q) + 1e-4; oc += max(0., dot(n, q / l) - .08) * smoothstep(1.1, .25, l); } ao = 1. - min(.85, oc / 6. * 1.7); }
        s = vec4(min(k.rgb, vec3(24.)) * mix(1., ao, k.a), 1.) * peso; }`, {a: v(this.col.texture), z: v(this.col.depthTexture), peso: v(1), giro: v(0), inv: v(new THREE.Matrix4()), pr: v(new THREE.Vector2())}, SUMA);
    this.baja = Q(`uniform float corte; uniform vec2 px; void main(){ vec3 k = vec3(0.); float w = 0.; for (int i = -2; i <= 2; i++) for (int j = -2; j <= 2; j++) { float g = exp(-float(i * i + j * j) * .35); vec3 q = texture(a, u + vec2(i, j) * px).rgb; if (corte > 0.) { q = min(q, vec3(6.)); float m = max(q.r, max(q.g, q.b)); q *= smoothstep(corte, corte * 2.2, m); } k += q * g; w += g; } s = vec4(k / w, 1.); }`, {a: v(), corte: v(0), px: v(new THREE.Vector2())});
    this.sube = Q(`uniform float k; uniform vec2 px; void main(){ vec3 q = vec3(0.); for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) q += texture(a, u + vec2(i, j) * px).rgb * (i == 0 ? 2. : 1.) * (j == 0 ? 2. : 1.); s = vec4(q / 16. * k, 1.); }`, {a: v(), k: v(1), px: v(new THREE.Vector2())}, SUMA);
    // mismo revelado que el motor actual (hombro suave desde 0,6 y gamma 2,2)
    this.fin = Q(`uniform float fr; void main(){ vec3 k = texture(a, u).rgb;
#ifdef DETALLE
      k += texture(b, u).rgb * .045; vec2 q = (u - .5) * vec2(.62, 1.); k *= 1. - .55 * dot(q, q); float l = dot(k, vec3(.3, .6, .1)); k = max(vec3(0.), mix(vec3(l), k, 1.05));
#endif
      k = mix(k, .6 + .4 * (1. - exp(-(k - .6) / .4)), step(.6, k)); k = pow(max(k, vec3(0.)), vec3(1. / 2.2)); float h = fract(sin(dot(gl_FragCoord.xy + fr, vec2(12.9898, 78.233))) * 43758.5453); s = vec4(k + (h - .5) / 255., 1.); }`, {a: v(this.suma.texture), b: v(this.brillo[0].texture), fr: v(0)});
  }
  vista(ojo: THREE.Vector3, mira: THREE.Matrix4, pr: THREE.Matrix4, pase: number) { // mira = matriz de mundo de la cámara
    (U.uOjo.value as THREE.Vector3).copy(ojo); const vi = mira.clone().invert(), vp = (U.uVP.value as THREE.Matrix4).multiplyMatrices(pr, vi); (this.cieloM.uniforms.inv.value as THREE.Matrix4).copy(vp).invert(); U.uPase.value = pase; }
  /** reparte la luz de los focos en una rejilla 3D, para que cada foco tiña lo que tiene cerca */
  rejilla(d: Float32Array, n: number, o0: number, bolas: Float32Array) {
    const X = 56, Y = 28, Z = 56, c = U.c.value as Float32Array, t = .7, q = this.rej.image.data as unknown as Float32Array; q.fill(0); const x0 = (Math.round(c[7] / t) - X / 2) * t, y0 = -1.4, z0 = (Math.round(c[9] / t) - Z / 2) * t;
    const pon = (x: number, y: number, z: number, r: number, g: number, b: number) => { const fx = (x - x0) / t - .5, fy = (y - y0) / t - .5, fz = (z - z0) / t - .5, R = 3; if (fx < -R || fy < -R || fz < -R || fx > X + R || fy > Y + R || fz > Z + R) return;
      for (let k = Math.max(0, Math.ceil(fz - R)); k <= Math.min(Z - 1, fz + R); k++) for (let j = Math.max(0, Math.ceil(fy - R)); j <= Math.min(Y - 1, fy + R); j++) for (let i = Math.max(0, Math.ceil(fx - R)); i <= Math.min(X - 1, fx + R); i++) { const e = ((i - fx) ** 2 + (j - fy) ** 2 + (k - fz) ** 2) * t * t, w = 1 / (.35 + e) * Math.max(0, 1 - e / (R * R * t * t)) ** 2, a = ((k * Y + j) * X + i) * 4; q[a] += r * w; q[a + 1] += g * w; q[a + 2] += b * w; } };
    for (let i = 0; i < n; i++) { const a = o0 + i * 16, g = d[a + 3]; if (g < .12) continue; const s = Math.min(.10, (d[a + 8] * d[a + 9] + d[a + 9] * d[a + 10] + d[a + 8] * d[a + 10]) * 2.2), k = g * s * .50; pon(d[a], d[a + 1], d[a + 2], (d[a + 12] * .7 + .3) * k, (d[a + 13] * .7 + .22) * k, (d[a + 14] * .7 + .12) * k); }
    pon(bolas[0], bolas[1], bolas[2], .16, .085, .025); (U.uGmin.value as THREE.Vector3).set(x0, y0, z0); (U.uGtam.value as THREE.Vector3).set(X * t, Y * t, Z * t); this.rej.needsUpdate = true;
  }
  async dibuja(f: number) {
    const g = gl!, r = await fetch(`${this.o.base}/${String(f).padStart(6, '0')}.bin`); if (!r.ok) throw new Error('falta el cuadro ' + f); const d = new Float32Array(await r.arrayBuffer()), c = U.c.value as Float32Array, N = this.o.muestras, De = !!this.o.detalle; c.set(d.subarray(0, 112));
    U.uSem.value = c[25]; const n = c[0], nb = c[2], ob = 112, op = 112 + nb * 16; (this.at.array as Float32Array).set(d.subarray(op, op + n * 16)); if (De) { const A = this.at.array as Float32Array, v = new Map<string, number>(); for (let i = 0; i < n; i++) { const k = i * 16, z = `${Math.round(A[k] * 50)},${Math.round(A[k + 1] * 25)},${Math.round(A[k + 2] * 50)}`, q = v.get(z); if (q === undefined) v.set(z, k); else { for (const j of [q, k]) if (A[j + 15] < 2) A[j + 15] += 2; } } } this.at.clearUpdateRanges(); this.at.addUpdateRange(0, n * 16); this.at.needsUpdate = true; for (const p of this.piezas) p.instanceCount = n; this.bolas.instanceCount = nb;
    const giro = (s: number) => { const h = (s - 1.5) * .0022, w = [d[74] * h, d[75] * h, d[76] * h], l = Math.hypot(...w), k = l > 1e-7 ? Math.sin(l / 2) / l : 0, C = Math.cos(l / 2), a = new THREE.Quaternion(w[0] * k, w[1] * k, w[2] * k, C).multiply(new THREE.Quaternion(d[70], d[71], d[72], d[73])); c.set([a.x, a.y, a.z, a.w], 70); };
    const canicas = (s: number) => { giro(s); const a = Math.min(2, Math.floor(s)), q = s - a; for (let i = 0; i < nb; i++) { const b = ob + i * 16, e = (k: number) => d[b + 4 + a * 3 + k] * (1 - q) + d[b + 7 + a * 3 + k] * q; this.bAt[0].setXYZW(i, e(0), e(1), e(2), d[b]); const me = d[b + 1] >= 10; this.bAt[1].setXYZW(i, d[b + 1] - (me ? 10 : 0), d[b + 2], d[b + 3], 1); this.bAt[2].setX(i, i ? (me ? 2 : 1) : 0); } this.bAt.forEach((a) => { a.needsUpdate = true; }); };
    canicas(1.5); if (De) this.rejilla(d, n, op, this.bAt[0].array as Float32Array);
    const V3 = THREE.Vector3, cam = new V3(c[4], c[5], c[6]), tgt = new V3(c[7], c[8], c[9]), fw = tgt.clone().sub(cam).normalize(), rt = new V3(-fw.z, 0, fw.x).normalize(), up = rt.clone().cross(fw), foc = 1.05 / Math.tan((c[10] * Math.PI / 360) * 1.02), L = new V3(c[11], c[12], c[13]), LX = new V3(L.z, 0, -L.x).normalize(), LY = L.clone().cross(LX); (U.uL.value as THREE.Vector3).copy(L);
    const bola = new V3(this.bAt[0].getX(0), this.bAt[0].getY(0), this.bAt[0].getZ(0)), near = .15, far = 1400, ay = near * H / W / foc, ax = near / foc, foco = bola.clone().sub(cam).dot(fw), ap = De ? .022 : 0;
    const sol = (i: number) => { const h = halton(i + 1, 5), k = halton(i + 1, 7), ra = .17 * Math.sqrt(h), an = 6.2831853 * k, l = L.clone().addScaledVector(LX, ra * Math.cos(an)).addScaledVector(LY, ra * Math.sin(an)).normalize(), R = 17, x = new V3(l.z, 0, -l.x).normalize(), y = l.clone().cross(x), ce = cam.clone().lerp(tgt, 1.15); ce.y = 2;
      const m = new THREE.Matrix4().makeBasis(x, y, l).setPosition(ce.addScaledVector(l, 40)), p = new THREE.Matrix4().makeOrthographic(-R, R, R, -R, 1, 80); this.vista(new V3(), m, p, 3); (U.uMS.value as THREE.Matrix4).copy(U.uVP.value); g.setRenderTarget(this.rs); g.clear(); g.render(this.sombraE, this.cam); };
    g.setClearColor(0, 0); U.uGiro.value = 0; sol(0);
    // lo que ve la canica principal en las seis direcciones: de ahí salen todos los reflejos
    { const D6 = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], U6 = [[0, -1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1], [0, -1, 0], [0, -1, 0]], p = new THREE.Matrix4().makePerspective(-.05, .05, .05, -.05, .05, far); U.uEsp.value = 0; if (this.pasto) this.pasto.visible = false; const tE = U.tE.value; U.tE.value = this.negro();
      for (let i = 0; i < 6; i++) { const z = new V3(...D6[i] as [number, number, number]).negate(), y = new V3(...U6[i] as [number, number, number]), x = y.clone().cross(z); this.vista(bola, new THREE.Matrix4().makeBasis(x, y, z).setPosition(bola), p, 1); const mm = this.cubo.texture; mm.generateMipmaps = i === 5; g.setRenderTarget(this.cubo, i); g.clear(); g.render(this.esc, this.cam); } U.tE.value = tE; if (this.pasto) this.pasto.visible = true; }
    g.setRenderTarget(this.suma); g.clear(); const u = (this.acum.material as THREE.RawShaderMaterial).uniforms;
    for (let i = 0; i < N; i++) {
      if (i) sol(i); if (N > 1) canicas(((i + .5) / N) * 3); const jx = (halton(i + 1, 2) - .5) * 2 * ax / W * 1.15, jy = (halton(i + 1, 3) - .5) * 2 * ay / H * 1.15, ra = ap * Math.sqrt(halton(i + 1, 5)), an = 6.2831853 * halton(i + 1, 7), lx = ra * Math.cos(an), ly = ra * Math.sin(an), sx = -lx * near / foco + jx, sy = -ly * near / foco + jy;
      const ojo = cam.clone().addScaledVector(rt, lx).addScaledVector(up, ly), m = new THREE.Matrix4().makeBasis(rt, up, fw.clone().negate()).setPosition(ojo), p = new THREE.Matrix4().makePerspective(-ax + sx, ax + sx, ay + sy, -ay + sy, near, far); U.uGiro.value = i * .618034;
      if (i % 4 === 0) { const E = new THREE.Matrix4().makeScale(1, -1, 1).setPosition(0, 2 * c[23], 0), me = E.clone().multiply(m).multiply(new THREE.Matrix4().makeScale(-1, 1, 1)), pe = new THREE.Matrix4().makePerspective(-ax * 1.06 - sx, ax * 1.06 - sx, ay * 1.06 + sy, -ay * 1.06 + sy, near, far); this.vista(new V3().setFromMatrixPosition(me), me, pe, 2); (U.uMR.value as THREE.Matrix4).copy(U.uVP.value); U.uCorte.value = c[23] + .002; U.uEsp.value = 0; this.pisoM.visible = false; if (this.pasto) this.pasto.visible = false; const q = U.tR.value; U.tR.value = null; g.setRenderTarget(this.refl); g.clear(); g.render(this.esc, this.cam); U.tR.value = q; this.pisoM.visible = true; if (this.pasto) this.pasto.visible = true; U.uEsp.value = 1; }
      this.vista(ojo, m, p, 0); g.setRenderTarget(this.col); g.clear(); g.render(this.esc, this.cam);
      u.peso.value = 1 / N; u.giro.value = i * .618034; u.inv.value.copy(p).invert(); u.pr.value.set(foc / 2, foc * W / H / 2); g.setRenderTarget(this.suma); this.acum.render(g);
    }
    if (De) { const b = (this.baja.material as THREE.RawShaderMaterial).uniforms, s = (this.sube.material as THREE.RawShaderMaterial).uniforms; let a: THREE.Texture = this.suma.texture, w = W, h = H; this.brillo.forEach((x, i) => { b.a.value = a; b.corte.value = i ? 0 : .95; b.px.value.set(1 / w, 1 / h); g.setRenderTarget(x); this.baja.render(g); a = x.texture; w = x.width; h = x.height; }); for (let i = 5; i > 0; i--) { const x = this.brillo[i]; s.a.value = x.texture; s.k.value = 1; s.px.value.set(1 / x.width, 1 / x.height); g.setRenderTarget(this.brillo[i - 1]); this.sube.render(g); } }
    (this.fin.material as THREE.RawShaderMaterial).uniforms.fr.value = f; g.setRenderTarget(null); this.fin.render(g); const x = g.getContext(); x.readPixels(0, 0, 1, 1, x.RGBA, x.UNSIGNED_BYTE, new Uint8Array(4));
  }
  ne?: THREE.CubeTexture | THREE.Texture;
  negro() { if (!this.ne) { const t = new THREE.WebGLCubeRenderTarget(4, {type: THREE.HalfFloatType}); for (let i = 0; i < 6; i++) { gl!.setRenderTarget(t, i); gl!.setClearColor(0x101830, 1); gl!.clear(); } gl!.setClearColor(0, 0); this.ne = t.texture; } return this.ne; }
}
