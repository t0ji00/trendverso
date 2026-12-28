// My Marble World: el juego de piezas. Lo usan el dibujo (motor.ts) y la comprobación (revisa.mjs), así miden lo mismo.
// Una obra es un archivo obra.js que llama a K: declara sus etapas, sus pasos y sus piezas, y el kit reparte los pasos entre las notas de la canción.
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

const PI = Math.PI;
export const ETAPAS = 7, RADIO = 7.4, ALTO = 14.5, FOV = 26, ANCHO = 1080, ALTURA = 1920;
export const ss = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); };
export const azar = (s) => () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
/** Valor entre claves [segundo, ...valores], suavizado para que ni la cámara ni la luz den tirones. */
export const claves = (K, t, an = 1.3) => {
  const lin = (x, k) => { let i = 0; while (i < K.length - 2 && x > K[i + 1][0]) i++; const a = K[i], b = K[i + 1], q = (x - a[0]) / (b[0] - a[0]); return a[k] + (b[k] - a[k]) * Math.min(1, Math.max(0, q)); };
  return K[0].slice(1).map((_, k) => { let s = 0, w = 0; for (let j = -80; j <= 80; j++) { const g = Math.exp(-(j * j) / 2100); s += g * lin(t + j / 80 * an, k + 1); w += g; } return s / w; });
};
export const MATERIALES = ['piedra', 'teja', 'madera', 'oro', 'metal', 'tela', 'hoja', 'vidrio', 'farol', 'liso', 'nieve', 'hielo', 'luz', 'agua', 'azulejo'];
const SUELOS = {
  pasto: {a: [.13, .30, .06], b: [.26, .43, .09], tierra: '#9c8058', roca: [[.24, .17, .14], [.42, .33, .28]]},
  arena: {a: [.62, .42, .22], b: [.80, .60, .34], tierra: '#c9a066', roca: [[.36, .20, .12], [.62, .40, .25]]},
  nieve: {a: [.72, .80, .90], b: [.92, .95, .99], tierra: '#b9c4d2', roca: [[.20, .23, .30], [.40, .45, .54]]},
  piedra: {a: [.30, .29, .30], b: [.46, .44, .43], tierra: '#8f8a84', roca: [[.17, .17, .20], [.34, .34, .38]]},
  tierra: {a: [.26, .15, .08], b: [.42, .26, .14], tierra: '#7d5c3c', roca: [[.22, .14, .10], [.38, .26, .19]]},
};
/** Colores del día: sol y las tres franjas del cielo (arriba, horizonte, abajo). */
const DIAS = {
  cielo: [1, .84, .62, .18, .42, .78, .42, .68, .86, .55, .74, .84],
  azul: [1, .86, .64, .05, .27, .66, .30, .55, .80, .52, .72, .86],
  rosa: [1, .78, .66, .46, .38, .76, .95, .62, .66, .92, .74, .76],
  menta: [1, .88, .68, .12, .52, .60, .48, .80, .72, .60, .84, .76],
  lila: [1, .80, .70, .30, .28, .74, .70, .60, .90, .74, .68, .88],
  dorado: [1, .76, .46, .28, .46, .72, .98, .78, .46, .95, .78, .56],
};

export class Kit {
  /** datos: {dur, fin, etapas: [[a, b] × 7], notas: [[segundo, midi, fuerza]…]} */
  constructor(datos) {
    this.fin = datos.fin; this.dur = datos.dur; this.et = datos.etapas.map((e) => e[0]); this.etFin = datos.etapas.map((e, i) => i < ETAPAS - 1 ? e[1] : datos.fin);
    this.notas = datos.notas.filter((n) => n[0] < datos.fin - .05).map(([t, midi, fuerza]) => ({t, midi, fuerza, etapa: Math.max(0, this.et.filter((e) => t >= e - .02).length - 1)}));
    this.golpe = (this.notas.find((n) => n.etapa === 1) ?? {t: this.et[1]}).t;
    this.geo = new Map(); this.piezas = []; this.r = azar(datos.semilla ?? 11); this._e = 0; this._paso = 0; this._marco = [new THREE.Matrix4(), 0, 1]; this._cam = null; this.globosC = []; this.espirales = []; this.aros = []; this.chispasX = []; this.luces = []; this.rocios = [];
    this.sueloQ = {tipo: 'pasto', radio: 6.85, foso: null, cascada: false, mar: false}; this.dia = DIAS.cielo; this.primeras = [];
  }
  // ---------- lugar
  suelo(q = {}) {
    const S = {...this.sueloQ, ...q}; if (!SUELOS[S.tipo]) throw new Error(`suelo: tipo «${S.tipo}» no existe (${Object.keys(SUELOS).join(', ')})`);
    if (S.radio > 7 || S.radio < 4) throw new Error('suelo: el radio va de 4 a 7'); if (S.cascada && !S.foso) throw new Error('suelo: la cascada necesita foso'); if (S.foso && !(S.foso[0] >= 1.5 && S.foso[1] > S.foso[0] + .3 && S.foso[1] < S.radio - .6)) throw new Error('suelo: foso [dentro, fuera] con dentro ≥ 1.5 y fuera < radio - 0.6');
    this.sueloQ = S;
  }
  get tierra() { return SUELOS[this.sueloQ.tipo]; }
  cielo(n) { if (!DIAS[n]) throw new Error(`cielo «${n}» no existe (${Object.keys(DIAS).join(', ')})`); this.dia = DIAS[n]; }
  // ---------- orden
  etapa(n) { if (!(n >= 1 && n <= ETAPAS)) throw new Error(`etapa(${n}): van de 1 a ${ETAPAS}`); this._e = n - 1; this._paso++; }
  paso() { this._paso++; }
  /** Lo que se ponga después cae con el acorde final, cuando se encienden las luces. */
  remate() { this._e = ETAPAS; this._paso++; }
  /** Dibuja `fn` con otro origen, giro (radianes, alrededor de Y) y tamaño: sirve para repetir una torre o una casa. */
  en(x, y, z, ry, fn, esc = 1) { const a = this._marco, M = new THREE.Matrix4().makeRotationY(ry).scale(new THREE.Vector3(esc, esc, esc)).setPosition(x, y, z); this._marco = [a[0].clone().multiply(M), a[1] + ry, a[2] * esc]; try { fn(); } finally { this._marco = a; } }
  /** Pone una pieza. y es su base. q: ry, rot [x,y,z], esc (número o [x,y,z]), modo 'cae'|'arco' (llega volando desde fuera)|'gira' (baja atornillándose)|'lado'|'brota', alto, recto, anima(x, t), libre (no pide apoyo). */
  pon(g, m, color, x, y, z, q = {}) {
    if (!this.geo.has(g)) throw new Error(`pon: no existe la forma «${g}»`); if (!MATERIALES.includes(m)) throw new Error(`pon: no existe el material «${m}» (${MATERIALES.join(', ')})`);
    if (![x, y, z].every(Number.isFinite)) throw new Error(`pon: posición inválida ${x}, ${y}, ${z}`); if (!['cae', 'lado', 'brota', 'arco', 'gira', undefined].includes(q.modo)) throw new Error(`pon: modo «${q.modo}» no existe`);
    const v = new THREE.Vector3(x, y, z).applyMatrix4(this._marco[0]), r = this.r, k = [r() - .5, r() - .5, r() - .5].map((u) => q.recto ? 0 : u * (g[0] === 'g' || q.anima ? .14 : .32)), e = (Array.isArray(q.esc) ? q.esc : [q.esc ?? 1, q.esc ?? 1, q.esc ?? 1]).map((u) => u * this._marco[2]);
    const p = {g, m, col: color, p: [v.x, v.y, v.z], ry: (q.ry ?? 0) + this._marco[1], rot: q.rot ?? null, esc: e, modo: q.modo ?? 'cae', alto: q.alto ?? 3.2, ti: k, anima: q.anima ?? null, libre: !!q.libre, etapa: this._e, paso: this._paso, cae: 0, nota: -1, i: 0, est: -1};
    this.piezas.push(p); return p;
  }
  // ---------- formas (la base queda en y = 0)
  forma(k, fn) { if (!this.geo.has(k)) { const G = fn(THREE); if (!G?.isBufferGeometry) throw new Error(`forma «${k}»: la función tiene que devolver una BufferGeometry`); if (!G.attributes.normal) G.computeVertexNormals(); this.geo.set(k, G); } return k; }
  caja(w, h, d, bisel = .045) { return this.forma(`c${w.toFixed(3)},${h.toFixed(3)},${d.toFixed(3)}`, () => { const G = new RoundedBoxGeometry(w, h, d, 2, Math.min(bisel, w * .3, h * .3, d * .3)); G.translate(0, h / 2, 0); return G; }); }
  torno(k, P, s = 40) { return this.forma('t' + k, () => new THREE.LatheGeometry(P.map((p) => new THREE.Vector2(Math.max(0, p[0]), p[1])), s)); }
  cilindro(r, h, r2 = r, lados = 36) { const b = Math.min(.035, h * .25, r * .3); return this.torno(`cil${r},${h},${r2},${lados}`, [[0, 0], [r - b, 0], [r, b], [r2, h - b], [Math.max(0, r2 - b), h], [0, h]], lados); }
  cono(r, h, lados = 36) { return this.torno(`cono${r},${h},${lados}`, [[0, 0], [r, 0], [r, .03], [0, h]], lados); }
  esfera(r) { return this.forma(`esf${r}`, () => { const G = new THREE.SphereGeometry(r, 32, 20); G.translate(0, r, 0); return G; }); }
  aro(R, r) { return this.forma(`aro${R},${r}`, () => { const G = new THREE.TorusGeometry(R, r, 14, 56); G.rotateX(PI / 2); G.translate(0, r, 0); return G; }); }
  /** Techo redondo de tejas. */
  techo(r, h) { const P = [[0, 0], [r, 0]], n = Math.max(5, Math.round(h * 4.2)); for (let i = 0; i < n; i++) { const a = i / n, b = (i + 1) / n, c = (u) => r * Math.pow(1 - u, 1.12), e = .035; P.push([c(a) + e, h * a + .01], [c(a) + e, h * a + .05], [c(b) + .008, h * b]); } P.push([0, h]); return this.torno(`techo${r},${h}`, P, 44); }
  piramide(w, h, d = w) { return this.forma(`pir${w},${h},${d}`, () => { let G = new THREE.CylinderGeometry(.001, Math.SQRT1_2, h, 4, 1); G.rotateY(PI / 4); G.scale(w, 1, d); G.translate(0, h / 2, 0); G = G.toNonIndexed(); G.computeVertexNormals(); return G; }); }
  /** Tejado a dos aguas: la cumbrera va a lo largo de z. */
  tejado(w, h, d) { return this.extruir(`tejado${w},${h},${d}`, [[-w / 2, 0], [w / 2, 0], [0, h]], d); }
  /** Figura plana [[x, y]…] con grosor `d`, centrada en z. */
  extruir(k, pts, d, bisel = .02) { return this.forma('e' + k, () => { const S = pts.isShape ? pts : new THREE.Shape(pts.map((p) => new THREE.Vector2(p[0], p[1]))), b = Math.min(bisel, d * .3), G = new THREE.ExtrudeGeometry(S, {depth: d - 2 * b, bevelEnabled: b > 0, bevelSize: b, bevelThickness: b, bevelSegments: 2, curveSegments: 20}); G.translate(0, 0, -d / 2 + b); return G; }); }
  tubo(k, pts, r) { return this.forma('u' + k, () => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(...p))), Math.max(12, pts.length * 8), r, 10)); }
  /** Marco de puerta con arco: hueco de w × h dentro de una pieza de W × H. */
  arco(W, H, w, h, d) { return this.forma(`arco${W},${H},${w},${h},${d}`, () => { const S = new THREE.Shape(), x = W / 2, r = w / 2, y = h - r; S.moveTo(-x, 0); S.lineTo(-x, H); S.lineTo(x, H); S.lineTo(x, 0); S.lineTo(r, 0); S.lineTo(r, y); S.absarc(0, y, r, 0, PI, false); S.lineTo(-r, 0); const G = new THREE.ExtrudeGeometry(S, {depth: d - .04, bevelEnabled: true, bevelSize: .015, bevelThickness: .02, bevelSegments: 2, curveSegments: 20}); G.translate(0, .015, -d / 2 + .02); return G; }); }
  /** Hoja con la parte de arriba redonda: puertas y ventanas. */
  hoja(w, h, d) { return this.forma(`hoja${w},${h},${d}`, () => { const S = new THREE.Shape(), r = w / 2; S.moveTo(-r, 0); S.lineTo(-r, h - r); S.absarc(0, h - r, r, PI, 0, true); S.lineTo(r, 0); const G = new THREE.ExtrudeGeometry(S, {depth: d, bevelEnabled: true, bevelSize: .012, bevelThickness: .012, bevelSegments: 2}); G.translate(0, 0, -d / 2); return G; }); }
  /** Piedra curva: 1/n de un anillo de radio r (y hueco r0). Gira con ry. */
  gajo(r, h, n, r0 = 0) { return this.forma(`g${r},${h},${n},${r0}`, () => { const S = new THREE.Shape(), a = PI / n, b = .028, m = 6, e = r - b, o = Math.max(r0 + b, b / Math.sin(a) + .02), q = b / e, w = Math.min(a * .8, b / o); for (let i = 0; i <= m; i++) { const u = -a + q + (2 * a - 2 * q) * i / m; i ? S.lineTo(e * Math.cos(u), e * Math.sin(u)) : S.moveTo(e * Math.cos(u), e * Math.sin(u)); } if (r0 > 0) for (let i = m; i >= 0; i--) { const u = -a + w + (2 * a - 2 * w) * i / m; S.lineTo(o * Math.cos(u), o * Math.sin(u)); } else S.lineTo(o, 0); const G = new THREE.ExtrudeGeometry(S, {depth: h - 2 * b, bevelEnabled: true, bevelSize: b, bevelThickness: b, bevelSegments: 2}); G.rotateX(-PI / 2); G.translate(0, b, 0); return G; }); }
  // ---------- conjuntos
  tono(cs) { return Array.isArray(cs) ? cs[Math.floor(this.r() * cs.length)] : cs; }
  /** Un piso redondo de n piedras. q.giro en piedras (0.5 traba con el piso de abajo), q.r0 = hueco. */
  anillo(m, colores, x, y, z, r, h, n, q = {}) { const g = this.gajo(r, h, n, q.r0 ?? 0); for (let k = 0; k < n; k++) this.pon(g, m, this.tono(colores), x, y, z, {ry: (k + (q.giro ?? 0)) * 2 * PI / n, modo: q.modo, alto: q.alto}); }
  arbol(x, y, z, q = {}) {
    const s = q.esc ?? 1, o = {modo: 'brota', esc: s}, T = q.tipo ?? 'redondo', M = '#7a4f30'; this.torno('tronco', [[0, 0], [.10, 0], [.07, .2], [.06, .72], [0, .72]], 12); const bol = (k, a, b) => this.forma(k, () => { const G = new THREE.IcosahedronGeometry(a, 3), p = G.attributes.position; for (let i = 0; i < p.count; i++) { const u = p.getX(i), v = p.getY(i), w = p.getZ(i), f = 1 + .07 * Math.sin(u * 5.5 / a + v * 9) * Math.sin(w * 9 + v * 5); p.setXYZ(i, u * f, v * f + b, w * f); } G.computeVertexNormals(); return G; });
    if (T === 'pino') { this.pon('ttronco', 'madera', M, x, y, z, o); this.pon(this.torno('pino', [[0, .28], [.40, .28], [.40, .32], [.22, .72], [.32, .72], [.31, .76], [.16, 1.1], [.23, 1.1], [.22, 1.14], [0, 1.6]], 20), 'hoja', q.color ?? '#2f6b45', x, y, z, o); }
    else if (T === 'palma') { this.pon(this.tubo('palma', [[0, 0, 0], [.03, .5, 0], [.12, 1, 0], [.28, 1.45, 0]], .055), 'madera', '#9a7448', x, y, z, o); const h = this.forma('palmera', () => { const S = new THREE.PlaneGeometry(.75, .2, 8, 2), p = S.attributes.position; for (let i = 0; i < p.count; i++) { const u = p.getX(i) + .375, w = p.getY(i) * Math.sin(PI * Math.min(1, u / .75 * .9 + .1)); p.setXYZ(i, u, .16 * Math.sin(u * 3.2) - .5 * u * u - Math.abs(w) * .35, w); } S.computeVertexNormals(); return S; }); for (let k = 0; k < 8; k++) this.pon(h, 'tela', q.color ?? this.tono(['#4c9a46', '#5bab4e']), x + .28 * s, y + 1.45 * s, z, {...o, ry: k * PI / 4, libre: true}); }
    else if (T === 'cactus') { const c = q.color ?? '#4f8a52'; this.pon(this.torno('cactus', [[0, 0], [.12, 0], [.14, .3], [.13, .9], [.07, 1.02], [0, 1.05]], 12), 'hoja', c, x, y, z, o); for (const d of [-1, 1]) this.pon(this.tubo('brazo' + d, [[0, .4, 0], [.24 * d, .42, 0], [.28 * d, .6, 0], [.28 * d, .85, 0]], .065), 'hoja', c, x, y, z, o); }
    else { const c = q.color ?? this.tono(['#4f8f3a', '#5fa044', '#3f7f3c', '#6fae4a']); this.pon('ttronco', 'madera', M, x, y, z, o); this.pon(bol('copa', .42, .72), 'hoja', c, x, y, z, {...o, ry: this.r() * 6}); this.pon(bol('copa2', .30, 1.12), 'hoja', c, x, y, z, {...o, ry: this.r() * 6}); }
  }
  mata(x, y, z, color) { this.pon(this.forma('mata', () => { const G = new THREE.IcosahedronGeometry(.2, 2); G.scale(1, .8, 1); G.translate(0, .12, 0); return G; }), 'hoja', color ?? this.tono(['#4f8f3a', '#5fa044', '#6fae4a']), x, y, z, {modo: 'brota', ry: this.r() * 6}); }
  flor(x, y, z, color) { this.pon(this.torno('flor', [[0, 0], [.012, 0], [.012, .10], [.05, .13], [.055, .16], [0, .18]], 7), 'hoja', color ?? this.tono(['#ffd34d', '#ff7f9c', '#ffffff', '#b58cff']), x, y, z, {modo: 'brota'}); }
  roca(x, y, z, r, color = '#8d8781') { this.pon(this.forma(`roca${r}`, () => { const G = new THREE.IcosahedronGeometry(r, 1), p = G.attributes.position; for (let i = 0; i < p.count; i++) { const u = p.getX(i), v = p.getY(i), w = p.getZ(i), f = 1 + .16 * Math.sin(u * 7 / r + 2) * Math.sin(w * 6 / r + v * 4 / r); p.setXYZ(i, u * f, v * f * .75 + r * .5, w * f); } G.computeVertexNormals(); return G; }), 'piedra', color, x, y, z, {ry: this.r() * 6}); }
  farol(x, y, z, esc = 1) { const o = {esc}; this.pon(this.torno('poste', [[0, 0], [.07, 0], [.07, .05], [.028, .08], [.028, .62], [.09, .65], [0, .66]], 14), 'madera', '#3b3532', x, y, z, o); this.pon(this.torno('foco', [[0, .66], [.07, .66], [.09, .80], [0, .84]], 14), 'farol', '#ffe2a8', x, y, z, o); this.pon(this.torno('gorro', [[0, .83], [.13, .83], [0, .97]], 14), 'madera', '#3b3532', x, y, z, o); }
  bandera(x, y, z, color, ry = -.5, esc = 1) { this.pon(this.torno('asta', [[0, 0], [.025, 0], [.025, .85], [.05, .88], [0, .94]], 10), 'oro', '#ffc44d', x, y, z, {esc}); this.pon(this.forma('bandera', () => { const G = new THREE.PlaneGeometry(.72, .36, 14, 3), q = G.attributes.position; for (let i = 0; i < q.count; i++) { const u = q.getX(i) + .36; q.setXYZ(i, u + .02, q.getY(i) * (1 - u * .75) + .62, 0); } return G; }), 'tela', color, x, y, z, {ry, esc}); }
  /** Ventana con marco pegada a una pared: (x, z) es el punto de la pared y `a` hacia dónde mira (radianes; 0 = +z). */
  ventana(x, y, z, a, w = .2, h = .32, marco = '#b99470') { const s = Math.sin(a), c = Math.cos(a), o = {modo: 'lado', ry: a}; this.pon(this.hoja(w * 1.5, h * 1.3, .03), 'piedra', marco, x, y - h * .12, z, o); this.pon(this.hoja(w, h, .05), 'vidrio', '#27455c', x + .025 * s, y, z + .025 * c, o); }
  _eje(c, e) { const M = this._marco[0]; return [new THREE.Vector3(...c).applyMatrix4(M), new THREE.Vector3(...e).transformDirection(M)]; }
  // ---------- movimientos para `anima`: x = segundos desde que cayó, t = segundo del video
  /** Gira sin parar alrededor de `centro` (en las coordenadas de `en`, si está dentro de uno). eje [x,y,z]; vel en vueltas por segundo. */
  gira(centro, eje, vel) { const [c, e] = this._eje(centro, eje); return (x) => ({centro: c, eje: e, ang: 2 * PI * vel * (x < 0 ? 0 : x - 1.2 * (1 - Math.exp(-x / 1.2)))}); }
  /** Va y viene (campana, columpio, puerta): amp en radianes, vel en idas y vueltas por segundo. */
  mece(centro, eje, amp, vel) { const [c, e] = this._eje(centro, eje); return (x) => ({centro: c, eje: e, ang: x < 0 ? 0 : amp * ss(0, 1.5, x) * Math.sin(2 * PI * vel * x)}); }
  /** Sube y baja despacio (barcos, globos amarrados). */
  flota(amp, vel, fase = 0) { return (x, t) => ({mueve: [0, amp * ss(0, 1, x) * Math.sin(2 * PI * vel * t + fase), 0]}); }
  /** Un paseo: puntos [x, y, z] que se recorren una y otra vez (si `vuelve`, va y regresa) a `vel` unidades por segundo desde el segundo t0. Devuelve (t) → {p, rumbo, anda}. */
  paseo(puntos, vel, t0, fase = 0, vuelve = true) {
    const Q = puntos.map((p) => new THREE.Vector3(...p)), V = vuelve ? [...Q, ...Q.slice(1, -1).reverse()] : Q, c = new THREE.CatmullRomCurve3(V, true, 'centripetal'), L = c.getLength();
    return (t) => { const x = Math.max(0, t - t0), s = x < 1 ? x * x / 2 : x - .5, u = (((fase + vel * s / L) % 1) + 1) % 1, p = c.getPointAt(u), d = c.getTangentAt(u); return {p, rumbo: Math.atan2(d.x, d.z), anda: s * vel}; };
  }
  /** Una personita (0.62 de alto) que camina por un paseo, o se queda en su sitio y saluda si `ruta` es un punto [x, y, z, rumbo]. Salta de alegría con el acorde final. q: ropa, piel, gorro ('turbante' | 'paja' | 'velo' | 'casco'), color del gorro, esc, lleva ('cesta' | 'farol'). */
  persona(ruta, q = {}) {
    const E = q.esc ?? 1, fijo = Array.isArray(ruta), r = this.r, w = r() * 6, ropa = q.ropa ?? this.tono(['#d8493f', '#2f8fa8', '#e9a23a', '#7a4fa3', '#3f8f5a', '#f4ead6']), piel = q.piel ?? this.tono(['#8d5a3a', '#b97f55', '#d9a37a', '#6e432b']), gc = q.color ?? this.tono(['#fff4de', '#e9a23a', '#2f8fa8', '#d8493f']), fin = this.fin, M = this._marco[0].clone();
    const base = (t) => { const o = fijo ? {p: new THREE.Vector3(ruta[0], ruta[1], ruta[2]), rumbo: (ruta[3] ?? 0) + .25 * Math.sin(t * .7 + w), anda: 0} : ruta(t), f = t - fin; let y = Math.abs(Math.sin(o.anda * 9 + w)) * .035; if (f > 0) y += Math.abs(Math.sin(f * 6.5 + w)) * .16 * ss(0, .3, f); else if (fijo) y += .012 * Math.sin(t * 3 + w); return {y, o, f}; };
    const pieza = (g, m, col, x, y, z, junta) => {
      const local = new THREE.Matrix4().makeTranslation(x, y, z), R = new THREE.Matrix4(), J = new THREE.Matrix4(), T = new THREE.Matrix4();
      const donde = (t) => { const {y: h, o, f} = base(t); R.makeRotationY(o.rumbo).setPosition(o.p.x, o.p.y + h * E, o.p.z); R.premultiply(M).multiply(T.makeScale(E, E, E)); if (junta) { const [jy, jx, fn] = junta, a = fn(o.anda, t, f); R.multiply(J.makeTranslation(jx, jy, 0)).multiply(T.makeRotationFromEuler(new THREE.Euler(...a))).multiply(J.makeTranslation(-jx, -jy, 0)); } return R.multiply(local); };
      const o0 = fijo ? {p: new THREE.Vector3(ruta[0], ruta[1], ruta[2])} : ruta(0), P = this.pon(g, m, col, o0.p.x + x * E, o0.p.y + y * E, o0.p.z + z * E, {modo: 'brota', recto: true, libre: true, esc: E}); P.donde = donde; return P;
    };
    const paso = (s) => (d) => [Math.sin(d * 9 + w) * .55 * s, 0, 0], brazo = (s) => (d, t, f) => f > 0 ? [-2.7 + .3 * Math.sin(f * 13 + w), 0, s * .25] : fijo && s > 0 ? [-2.4 - .35 * Math.sin(t * 7 + w) * ss(.2, .8, Math.sin(t * .8 + w)), 0, .35 * s] : q.lleva && s > 0 ? [-1.1, 0, 0] : [-Math.sin(d * 9 + w) * .6 * s, 0, s * .1];
    const bota = this.torno('p_pierna', [[0, 0], [.036, 0], [.04, .03], [.026, .06], [.028, .2], [0, .2]], 12), tun = this.torno('p_tunica', [[0, .13], [.115, .13], [.12, .15], [.088, .28], [.078, .40], [.05, .45], [0, .45]], 20), bra = this.torno('p_brazo', [[0, .22], [.022, .23], [.027, .3], [.026, .4], [0, .42]], 10), cab = this.forma('p_cabeza', () => { const G = new THREE.SphereGeometry(.078, 22, 16); G.translate(0, .525, 0); return G; }), ojo = this.forma('p_ojo', () => { const G = new THREE.SphereGeometry(.0105, 8, 6); G.translate(0, .533, .073); return G; });
    pieza(bota, 'madera', '#4a3226', -.042, 0, 0, [.2, -.042, paso(1)]); pieza(bota, 'madera', '#4a3226', .042, 0, 0, [.2, .042, paso(-1)]); pieza(tun, 'tela', ropa, 0, 0, 0); pieza(this.torno('p_faja', [[.088, .275], [.094, .28], [.092, .315], [.084, .32]], 20), 'tela', gc, 0, 0, 0);
    for (const s of [-1, 1]) pieza(bra, 'tela', ropa, s * .092, 0, 0, [.41, s * .092, brazo(s)]); pieza(cab, 'liso', piel, 0, 0, 0); for (const s of [-1, 1]) pieza(ojo, 'liso', '#1d1512', s * .027, 0, 0);
    const G = q.gorro ?? 'turbante';
    if (G === 'turbante') { pieza(this.torno('p_turbante', [[.06, .545], [.092, .555], [.1, .585], [.085, .622], [.045, .645], [0, .65]], 18), 'tela', gc, 0, 0, 0); }
    else if (G === 'paja') pieza(this.torno('p_paja', [[0, .575], [.165, .555], [.16, .57], [.075, .595], [.06, .65], [0, .665]], 20), 'madera', '#e2c077', 0, 0, 0);
    else if (G === 'velo') pieza(this.torno('p_velo', [[.105, .42], [.1, .5], [.09, .57], [.055, .615], [0, .625]], 18), 'tela', gc, 0, 0, -.018);
    else pieza(this.torno('p_casco', [[.095, .55], [.1, .56], [.085, .6], [.045, .63], [0, .64]], 18), 'liso', gc, 0, 0, 0);
    if (q.lleva === 'cesta') { pieza(this.torno('p_cesta', [[0, .66], [.09, .66], [.12, .74], [.11, .74], [.08, .69], [0, .69]], 16), 'madera', '#b98a4a', 0, 0, 0); for (let k = 0; k < 4; k++) pieza(this.esfera(.035), 'liso', this.tono(['#e23b3b', '#f2a33a', '#7fb542']), .045 * Math.cos(k * 1.6), .70, .045 * Math.sin(k * 1.6)); }
    if (q.lleva === 'farol') pieza(this.torno('p_farol', [[0, .1], [.035, .1], [.045, .15], [.02, .19], [0, .2]], 12), 'farol', '#ffe2a8', .092, .08, .17);
  }
  /** Cuerda con banderines (o faroles si m = 'farol') que cuelga entre dos puntos y se mece. */
  guirnalda(a, b, colores, q = {}) {
    const A = new THREE.Vector3(...a), D = new THREE.Vector3(...b).sub(A), L = D.length(), n = q.n ?? Math.max(4, Math.round(L / .3)), cae = q.cae ?? L * .13, en = (u) => [a[0] + D.x * u, a[1] + D.y * u - cae * 4 * u * (1 - u), a[2] + D.z * u], ry = Math.atan2(D.x, D.z) - PI / 2, k = [...a, ...b].map((x) => x.toFixed(2)).join();
    this.pon(this.tubo('cuerda' + k, Array.from({length: 9}, (_, i) => en(i / 8)), .014), 'madera', '#6b4a30', 0, 0, 0, {modo: 'brota', recto: true, libre: true}); const far = q.m === 'farol', g = far ? this.torno('g_farol', [[0, -.2], [.04, -.2], [.06, -.13], [.045, -.05], [.015, -.02], [0, 0]], 12) : this.extruir('g_pico', [[-.095, 0], [0, -.24], [.095, 0]], .016, .003);
    for (let i = 0; i < n; i++) { const p = en((i + .5) / n), w = i * .9; this.pon(g, far ? 'farol' : 'tela', far ? '#ffdf9e' : colores[i % colores.length], ...p, {ry, modo: 'brota', recto: true, libre: true, anima: this._mecido(p, ry, w)}); }
  }
  _mecido(p, ry, w) { const [c, e] = this._eje(p, [Math.cos(ry), 0, -Math.sin(ry)]); return (x, t) => ({centro: c, eje: e, ang: .28 * Math.sin(t * 2.3 + w) + .12 * Math.sin(t * 5.1 + w * 2)}); }
  /** Repite una pieza pequeña alrededor de un muro redondo: relieves, clavos, molduras. */
  friso(g, m, colores, x, y, z, r, n, q = {}) { for (let k = 0; k < n; k++) { const a = (k + (q.giro ?? 0)) * 2 * PI / n; this.pon(g, m, this.tono(colores), x + r * Math.sin(a), y, z + r * Math.cos(a), {ry: a, modo: q.modo ?? 'lado'}); } }
  /** Gotas que saltan sin parar donde cae un chorro, desde que cae la última pieza puesta. */
  rocio(x, y, z, ancho = .3, fuerza = 1) { const p = this.piezas[this.piezas.length - 1], v = new THREE.Vector3(x, y, z).applyMatrix4(this._marco[0]); this.rocios.push({de: p, p: [v.x, v.y, v.z], a: ancho, f: fuerza}); }
  // ---------- efectos y cámara
  globos(...cs) { this.globosC.push(...cs); }
  /** Chispas que suben en espiral alrededor de (x, z), entre las alturas y0 e y1, mientras dura la etapa (desde/hasta: 0 a 1 de la etapa). */
  espiral(etapa, desde, hasta, x, z, r, y0, y1) { this.espirales.push({a: this.en_etapa(etapa, desde), b: this.en_etapa(etapa, hasta), x, z, r, y0, y1}); }
  /** Chorro de chispas en el segundo t. */
  chispas(t, x, y, z, n = 40, fuerza = 3, color = '#ffb347') { this.chispasX.push({t, p: [x, y, z], n, f: fuerza, c: color}); }
  /** Aro de luz que se abre en el segundo t. */
  onda(t, x, y, z, r, color = '#ffc46b') { this.aros.push({t, p: [x, y, z], r, c: color}); }
  /** Luz cálida que se enciende con el acorde final. */
  luz(x, y, z) { if (this.luces.length < 8) this.luces.push([x, y, z]); }
  en_etapa(n, f) { const i = Math.min(ETAPAS, Math.max(1, n)) - 1; return this.et[i] + (this.etFin[i] - this.et[i]) * f; }
  /** Notas altas separadas: buenos momentos para un efecto propio. */
  get altas() { if (!this._altas) { const v = [...this.notas].filter((n) => n.t > this.golpe + 1).sort((a, b) => b.midi - a.midi || b.fuerza - a.fuerza), o = []; for (const n of v) if (o.length < 14 && o.every((x) => Math.abs(x - n.t) > 3.2)) o.push(n.t); this._altas = o.sort((a, b) => a - b); } return this._altas; }
  /** [[etapa, fracción 0-1, giro°, elevación°, distancia, altura que mira]…] en orden; después del final use etapa 8 (fracción = segundos/4). */
  camara(L) { let u = -9; this._cam = L.map((c) => { if (c.length !== 6 || !c.every(Number.isFinite)) throw new Error('camara: cada clave lleva 6 números'); const t = c[0] >= 8 ? this.fin + 4 * c[1] : this.en_etapa(c[0], c[1]); if (t <= u) throw new Error(`camara: la clave ${JSON.stringify(c)} no va después de la anterior`); u = t; return [t, ...c.slice(2)]; }); if (L.length < 6) throw new Error('camara: hacen falta al menos 6 claves'); }
  /** Giro, elevación, distancia y altura en el segundo t. */
  camaraEn(t) { return claves(this._cam, t, 1.7); }
  ojo(t) { const [az, el, di, my] = this.camaraEn(t), a = az * PI / 180, e = el * PI / 180, mira = new THREE.Vector3(0, my, 0); return {mira, di, ojo: new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).multiplyScalar(di).add(mira)}; }

  // ---------- reparto: cada paso a sus notas
  reparte() {
    if (!this._cam) throw new Error('Falta la cámara: llama K.camara([...])');
    const n0 = this.notas.filter((n) => n.etapa === 0), s = Math.min(5, Math.max(1, Math.floor(n0.length / 3))); this.primeras = n0.slice(0, s).map((n) => n.t); // con las primeras notas aparece el suelo
    const usadas = new Set();
    for (let e = 0; e <= ETAPAS; e++) {
      const N = e === ETAPAS ? [{t: this.fin}] : e === 0 ? n0.slice(s) : this.notas.filter((n) => n.etapa === e), P = new Map(); for (const p of this.piezas) if (p.etapa === e) P.has(p.paso) ? P.get(p.paso).push(p) : P.set(p.paso, [p]);
      const v = [...P.values()]; if (!v.length) continue; if (!N.length) throw new Error(`La etapa ${e + 1} no tiene notas`);
      // cuántas notas le tocan a cada paso, según sus piezas; ningún paso se queda sin nota mientras alcancen
      let ini; if (v.length >= N.length) ini = v.map((_, i) => [Math.floor(i * N.length / v.length), 1]);
      else { const libres = N.length - v.length, tot = v.reduce((a, x) => a + x.length - 1, 0) || 1; let ac = 0, pos = 0; ini = v.map((x) => { const a = Math.round(ac / tot * libres); ac += x.length - 1; const n = 1 + Math.round(ac / tot * libres) - a, o = [pos, n]; pos += n; return o; }); }
      v.forEach((ps, i) => { const [a, n] = ini[i], c = ps.map((_, j) => Math.floor(j * n / ps.length)); ps.forEach((p, j) => { const k = Math.min(N.length - 1, a + c[j]), hermanas = c.filter((x) => x === c[j]).length, orden = c.slice(0, j).filter((x) => x === c[j]).length; p.cae = N[k].t + Math.min(.05, .012 * hermanas) * orden / hermanas; p.nota = N[k].t; usadas.add(N[k].t); }); });
    }
    this.usadas = usadas; this.alto = Math.max(1, ...this.piezas.map((p) => this.caja3(p).max.y));
  }
  /** Matriz de una pieza ya puesta. */
  matriz(p) { const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, p.ry, 0)); if (p.rot) q.multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(...p.rot))); return new THREE.Matrix4().compose(new THREE.Vector3(...p.p), q, new THREE.Vector3(...p.esc)); }
  caja3(p) { if (!p.caja) { const G = this.geo.get(p.g); if (!G.boundingBox) G.computeBoundingBox(); p.caja = G.boundingBox.clone().applyMatrix4(this.matriz(p)); } return p.caja; }
}
/** Corre el código de una obra. */
export const arma = (codigo, datos, correr) => { const K = new Kit(datos); correr(codigo, K, THREE); if (!K.piezas.length) throw new Error('La obra no puso ninguna pieza'); K.reparte(); return K; };
