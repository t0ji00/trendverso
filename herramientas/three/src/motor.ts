// Dibuja una toma exportada de Blender con Three.js. Cada cuadro es el promedio de N pasadas:
// suaviza bordes, desenfoca el movimiento y el fondo y ablanda las sombras, como hace Eevee.
import * as THREE from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {RectAreaLightUniformsLib} from 'three/examples/jsm/lights/RectAreaLightUniformsLib.js';
import {FullScreenQuad} from 'three/examples/jsm/postprocessing/Pass.js';
import {naturaleza} from './naturaleza';

type Luz = {e: number[]; c: number[][]; tipo: string; energia: number; color: number[]; radio: number; tam: number; angulo: number; cono: number; suave: number; sombra: boolean; m: number[][]};
type Fx = {resplandor?: number; umbral?: number; grano?: number; vineta?: number; niebla?: {dens: number; alto: number; caida: number; col: number[]; luz: number}};
type Datos = {fx?: Fx; f0: number; fondo: number[] | null; brillo?: Record<string, number[]>; cielo?: number[]; telas?: {n: string; v: number; i: number[]}[]; cuadros: number; camara: {m: number[]; lente: number; foco: number; f: number}[]; luces: Luz[]; vis: Record<string, number[]>};
const W = 1080, H = 1920, OBTURADOR = 0.35;
const halton = (i: number, b: number) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
let gl: THREE.WebGLRenderer | null = null;
const VERT = 'varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0., 1.); }';

const comun = {seg: {value: 0}, giro: {value: 0}, res: {value: new THREE.Vector2(W, H)}, espejo: {value: null as THREE.Texture | null}, mEsp: {value: new THREE.Matrix4()}, hayEsp: {value: 0}, esp: {value: 1}};
const F = (x: number) => (Number.isInteger(x) ? x + '.' : String(x)), V3 = (c: number[]) => `vec3(${c.slice(0, 3).map(F).join(',')})`;
// ruido suave guardado una vez en una textura 3D que se repite: leerlo es mucho más rápido que calcularlo en cada punto
let ruido3: THREE.Data3DTexture | null = null;
function ruido() {
  if (ruido3) return ruido3;
  const C = 32, K = 4, n = C * K, g = new Float32Array(C * C * C * 3), d = new Uint16Array(n * n * n); let x = 12345; const az = () => { x = (Math.imul(x, 1103515245) + 12345) & 0x7fffffff; return x / 0x7fffffff; };
  for (let i = 0; i < C * C * C; i++) { const z = az() * 2 - 1, t = az() * 6.2831853, r = Math.sqrt(1 - z * z); g[i * 3] = r * Math.cos(t); g[i * 3 + 1] = r * Math.sin(t); g[i * 3 + 2] = z; }
  const fa = (t: number) => t * t * t * (t * (t * 6 - 15) + 10), W1 = Array.from({length: K}, (_, i) => i / K), F1 = W1.map(fa);
  const p = (i: number, j: number, k: number, a: number, b: number, c: number) => { const q = (((k % C) * C + (j % C)) * C + (i % C)) * 3; return g[q] * a + g[q + 1] * b + g[q + 2] * c; };
  for (let z = 0; z < n; z++) for (let y = 0; y < n; y++) for (let w = 0; w < n; w++) {
    const i = w >> 2, j = y >> 2, k = z >> 2, a = W1[w & 3], b = W1[y & 3], c = W1[z & 3], u = F1[w & 3], v = F1[y & 3], t = F1[z & 3], m = (A: number, B: number, q: number) => A + (B - A) * q;
    d[(z * n + y) * n + w] = THREE.DataUtils.toHalfFloat(1.1 * m(m(m(p(i, j, k, a, b, c), p(i + 1, j, k, a - 1, b, c), u), m(p(i, j + 1, k, a, b - 1, c), p(i + 1, j + 1, k, a - 1, b - 1, c), u), v), m(m(p(i, j, k + 1, a, b, c - 1), p(i + 1, j, k + 1, a - 1, b, c - 1), u), m(p(i, j + 1, k + 1, a, b - 1, c - 1), p(i + 1, j + 1, k + 1, a - 1, b - 1, c - 1), u), v), t));
  }
  ruido3 = new THREE.Data3DTexture(d, n, n, n); ruido3.format = THREE.RedFormat; ruido3.type = THREE.HalfFloatType; ruido3.minFilter = ruido3.magFilter = THREE.LinearFilter; ruido3.wrapS = ruido3.wrapT = ruido3.wrapR = THREE.RepeatWrapping; ruido3.needsUpdate = true; return ruido3;
}
const RUIDO = `
uniform mediump sampler3D tvR;
float tvh(vec3 p){ p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float tvf(vec3 p, int n, float r){ float s = 0., a = 1., t = 0.; for (int k = 0; k <= n; k++) { s += a * texture(tvR, p / 32.).r; t += a; a *= r; p = p * 2. + 11.7; } return .5 + .5 * s / t; }`;
/** Añade al material de Three lo que en Blender hacen los nodos: manchas, relieve, ladrillo, charcos, degradado, niebla y reflejo del piso */
function viste(M: THREE.MeshStandardMaterial, X: any, espejo: boolean, reposo: boolean) {
  M.customProgramCacheKey = () => JSON.stringify(X) + espejo + reposo;
  M.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, {tvEsp: comun.esp, tvR: {value: ruido()}, tvS: comun.seg, tvGiro: comun.giro, tvEspejo: comun.espejo, tvM: comun.mEsp, tvHay: comun.hayEsp});
    const en = (que: 'vertexShader' | 'fragmentShader', a: string, b: string) => { if (!sh[que].includes(a)) throw new Error('falta en el shader ' + a); sh[que] = sh[que].replace(a, a + '\n' + b); };
    en('vertexShader', '#include <common>', `varying vec3 tvO, tvW; ${reposo ? 'attribute vec3 reposo;' : ''}`);
    
        // hojas y pasto que se mecen; olas: suma de cinco senos con su pendiente exacta, planas cerca de la orilla
        if (X.ondea) en('vertexShader', '#include <begin_vertex>', `{ vec3 w = (modelMatrix * vec4(position, 1.)).xyz; float k = ${X.ondea[1] < 0.5 ? 'pow(clamp((position.y + .03) / .14, 0., 1.3), 2.)' : '1.'} * ${F(X.ondea[0])}, r = .6 + .4 * sin(tvS * .55 + w.x * .13 + w.z * .09); transformed += k * r * vec3(sin(tvS * 1.9 + w.x * .55 + w.z * .3) + .35 * sin(tvS * 5.1 + w.x * 3.1 + w.z * 2.3), .18 * sin(tvS * 3.7 + w.x * 2.7 + w.y * 2.), .6 * sin(tvS * 1.4 + w.z * .7 + w.x * .2)); }`);
        if (X.olas) {
          en('vertexShader', '#include <common>', `varying float tvCr; vec3 tvOla(vec2 q){ float o = -q.y, a = ${F(X.olas[0])} * smoothstep(${F(X.olas[1])}, ${F(X.olas[1] + 22)}, o); vec3 r = vec3(0.); vec2 d[5] = vec2[5](vec2(.12, .99), vec2(-.35, .94), vec2(.52, .85), vec2(-.7, .71), vec2(.9, .43)); float L[5] = float[5](17., 9.3, 5.1, 2.9, 1.7), h[5] = float[5](.5, .26, .14, .07, .04); for (int i = 0; i < 5; i++) { float k = 6.2831853 / L[i], f = k * dot(d[i], q) + tvS * sqrt(9.8 * k) * .8 + float(i) * 1.7, s = sin(f); r += h[i] * vec3(k * cos(f) * d[i], s); } return r * a; }`);
          en('vertexShader', '#include <beginnormal_vertex>', `vec3 tvo = tvOla(position.xz); objectNormal = normalize(vec3(-tvo.x, 1., -tvo.y));`);
          en('vertexShader', '#include <begin_vertex>', `transformed.y += tvo.z; tvCr = tvo.z / ${F(X.olas[0])};`);
        }
        if (X.llama) en('vertexShader', '#include <begin_vertex>', `{ float h = clamp((position.y - ${F(X.llama[0])}) / ${F(X.llama[1])}, 0., 1.3), p = position.x * 23.; transformed.y += h * .11 * (sin(tvS * 11. + p) + .6 * sin(tvS * 17.3 + p * 1.7)); transformed.x += h * h * .035 * (sin(tvS * 7.1 + p) + .7 * sin(tvS * 12.7 + p * .6)); }`);
        en('vertexShader', '#include <common>', `uniform float tvS;`);      // al final: cada añadido queda delante del anterior
        en('vertexShader', '#include <project_vertex>', `vec3 tvq = ${reposo ? 'reposo' : 'position'}; tvO = vec3(tvq.x, -tvq.z, tvq.y); tvW = (modelMatrix * vec4(transformed, 1.)).xyz;`);
    en('fragmentShader', '#include <common>', `varying vec3 tvO, tvW; uniform float tvGiro, tvHay, tvEsp; uniform sampler2D tvEspejo; uniform mat4 tvM; float tvC = 0.;` + RUIDO);
    let col = '', rug = '', nor = '';
    if (X.olas) { en('fragmentShader', '#include <common>', 'varying float tvCr;'); col += `float tvEs = smoothstep(.42, .8, tvCr + .45 * (tvf(vec3(tvW.xz * 1.7, 2.), 4, .6) - .5)); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.62), tvEs * .8);`; rug += `roughnessFactor = mix(roughnessFactor, .8, tvEs);`; }
    if (X.agua || X.cae || X.llama) en('fragmentShader', '#include <common>', 'uniform float tvS;');
    // agua quieta que tiembla: suma de ondas con su pendiente; en una fuente, además, anillos y espuma donde caen los hilos
    if (X.agua) {
      const [a, v, e] = X.agua as number[];
      col += `vec2 tvP = vec2(0.); { vec2 q = tvW.xz, d[5] = vec2[5](vec2(.8, .6), vec2(-.55, .83), vec2(.2, -.98), vec2(-.95, -.3), vec2(.62, -.78)); float k[5] = float[5](2.3, 3.7, 5.9, 9.1, 13.7); for (int i = 0; i < 5; i++) tvP += d[i] * cos(k[i] * dot(d[i], q) + tvS * ${F(v)} * sqrt(9.8 * k[i]) * .45 + float(i) * 2.1) * .42; tvP *= ${F(a)}; }
        diffuseColor.rgb *= .80 + .42 * tvf(vec3(tvW.xz * 1.9 + tvP * 2., tvS * ${F(v)} * .55), 2, .5);`;
      if (e > 0) col += `{ float r = length(tvO.xy), R = tvW.y > ${F(0.8 * e)} ? ${F(0.62 * e)} : ${F(1.11 * e)}, l = abs(r - R); vec2 u = vec2(tvO.x, -tvO.y) / max(r, .01); tvP += u * sign(r - R) * cos(l * 34. - tvS * 13.) * exp(-l * 3.2) * ${F(a * 2.2)}; float es = smoothstep(.16, .02, l) * smoothstep(.40, .62, tvf(vec3(tvO.xy * 13., tvS * 5.), 2, .6)); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.70, .76, .78), es * .85); }`;
      nor += `normal = normalize(normal - (viewMatrix * vec4(tvP.x, 0., tvP.y, 0.)).xyz);`;
    }
    // hilos que caen: gotas que bajan con la aceleración real (la altura da el tiempo de caída)
    if (X.cae) { const e = X.cae[0] as number; col += `{ bool alto = length(tvO.xy) < ${F(0.8 * e)}; float z = tvO.z / ${F(e)}, u = sqrt(clamp(alto ? (2. - z) / .74 : (1.24 - z) / .82, 0., 1.)); diffuseColor.a *= smoothstep(.40, .56, tvf(vec3(atan(tvO.y, tvO.x) * 46., u * 5. - tvS * ${F(12 / Math.sqrt(e))}, alto ? 9. : 3.), 1, .5)) * (1. - .35 * u); }`; }
    if (X.llama) en('fragmentShader', '#include <emissivemap_fragment>', `totalEmissiveRadiance *= .72 + .56 * tvf(vec3(tvW.x * 7., tvW.y * 5. - tvS * 6., tvS * 2.), 2, .5);`);
    if (X.lad) col += `{ vec2 q = vec2(tvO.x + tvO.y, tvO.z); vec2 b = vec2(${F(X.lad.w)}, ${F(X.lad.h)}), c = floor(q / b), g = q - c * b; float d = min(min(g.x, g.y), min(b.x - g.x, b.y - g.y)); tvC = 1. - smoothstep(${F(X.lad.g * 0.98)}, ${F(X.lad.g)}, d); diffuseColor.rgb = mix(mix(${V3(X.lad.c1)}, ${V3(X.lad.c2)}, clamp(tvh(vec3(c, 3.)) + ${F(X.lad.b ?? 0)}, 0., 1.)), ${V3(X.lad.m)}, tvC); }`;
    if (X.mancha || X.rug) col += `float tvN = tvf(tvO * 3.1, 5, .62);`;
    if (X.mancha) col += `diffuseColor.rgb *= mix(${F(X.mancha[0])}, ${F(X.mancha[1])}, clamp((tvN - .33) / .34, 0., 1.));`;
    if (X.lad?.r) rug += `roughnessFactor = mix(${F(X.lad.r[0])}, ${F(X.lad.r[1])}, tvC);`;
    if (X.rug) rug += `roughnessFactor = mix(${F(X.rug[0])}, ${F(X.rug[1])}, clamp((tvN - .3) / .4, 0., 1.));`;
    if (X.mojado) { col += `float tvA = smoothstep(${F(X.mojado[0])}, ${F(X.mojado[1])}, tvf(vec3(tvW.x, -tvW.z, tvW.y) * ${F(X.mojado[2])}, 4, .55)); diffuseColor.rgb *= mix(.62, .30, tvA);`; rug += `roughnessFactor = mix(roughnessFactor * .62, .035, tvA);`; nor += `normal = normalize(mix(normal, nonPerturbedNormal, tvA * .96));`; }
    if (X.bulto) nor += `{ vec3 q = tvO * ${F(X.bulto[1])}; float an = length(fwidth(q)), h = tvf(q, 3, .5) * ${F(X.bulto[0])} * smoothstep(1.6, .35, an)${X.mojado ? ' * (1. - tvA)' : ''}; vec3 sx = dFdx(-vViewPosition), sy = dFdy(-vViewPosition), r1 = cross(sy, normal), r2 = cross(normal, sx); float de = dot(sx, r1) * (gl_FrontFacing ? 1. : 1.); vec3 gr = sign(de) * (dFdx(h) * r1 + dFdy(h) * r2); normal = normalize(abs(de) * normal - gr); }`;
    if (col) en('fragmentShader', '#include <color_fragment>', col);
    if (rug) en('fragmentShader', '#include <roughnessmap_fragment>', rug);
    if (nor) en('fragmentShader', '#include <normal_fragment_maps>', nor);
    if (X.grad) en('fragmentShader', '#include <emissivemap_fragment>', `totalEmissiveRadiance = mix(${V3(X.grad.c0)}, ${V3(X.grad.c1)}, clamp(max(0., 1. - length(tvO * ${V3(X.grad.esc)})) / ${F(X.grad.p)}, 0., 1.)) * ${F(X.grad.k)};`);
    if (X.brilla) en('fragmentShader', '#include <emissivemap_fragment>', `totalEmissiveRadiance = diffuseColor.rgb * max(0., tvC * ${F(X.brilla[0])} + ${F(X.brilla[1])});`);
    en('fragmentShader', '#include <lights_fragment_maps>', '#if defined(RE_IndirectSpecular)\n radiance *= tvEsp;\n#endif\n');      // dentro de un cuarto lo que se refleja son las paredes, no el cielo
    if (espejo) en('fragmentShader', '#include <lights_fragment_maps>', `if (tvHay > .5) { vec4 q = tvM * vec4(tvW, 1.); float a = roughnessFactor * roughnessFactor, z = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))) + tvGiro), y = fract(z * 7.31 + tvGiro * 3.7), t = 6.2831853 * z; vec3 dn = normal - ${X.olas ? 'normalize((viewMatrix * vec4(0., 1., 0., 0.)).xyz)' : 'nonPerturbedNormal'}; vec2 uvE = q.xy / q.w + dn.xy * .12 + vec2(cos(t), 2.2 * sin(t)) * sqrt(y) * a * .32; vec4 e = texture2D(tvEspejo, uvE); radiance = mix(radiance, e.rgb, e.a * (1. - .55 * smoothstep(.3, .6, roughnessFactor))); }`);
    if (X.bruma) en('fragmentShader', '#include <opaque_fragment>', `gl_FragColor.rgb = mix(gl_FragColor.rgb, ${V3(X.bruma.slice(3))}, ${F(X.bruma[2])} * smoothstep(${F(X.bruma[0])}, ${F(X.bruma[1])}, length(vViewPosition)));`);
  };
}
const borde = (b: any) => new THREE.ShaderMaterial({transparent: true, depthWrite: false, side: THREE.DoubleSide, vertexColors: !!b.vc,
  vertexShader: `varying vec3 n, p; varying float k; void main(){ vec4 q = modelViewMatrix * vec4(position, 1.); n = normalMatrix * normal; p = q.xyz; k = ${b.vc ? 'color.r' : '1.'}; gl_Position = projectionMatrix * q; }`,
  fragmentShader: `varying vec3 n, p; varying float k; void main(){ gl_FragColor = vec4(${V3(b.c)}, clamp(pow(abs(dot(normalize(n), normalize(p))), ${F(b.pot)}) * ${F(b.a)} * k, 0., 1.)); }`});

const color = new THREE.WebGLRenderTarget(W, H, {type: THREE.HalfFloatType, depthTexture: new THREE.DepthTexture(W, H, THREE.UnsignedIntType)});
const suma = new THREE.WebGLRenderTarget(W, H, {type: THREE.FloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false});
// resplandor: lo que pasa del umbral se achica, se difumina en cuatro tamaños y se suma antes de la curva de color
    const HF = {type: THREE.HalfFloatType, depthBuffer: false} as const; let brillos: THREE.WebGLRenderTarget[][] | null = null;
    const reflejo = new THREE.WebGLRenderTarget(W * 0.6, H * 0.6, {type: THREE.HalfFloatType});

export class Motor {
  escena = new THREE.Scene(); cam = new THREE.PerspectiveCamera(50, W / H, 0.03, 900); mezcla!: THREE.AnimationMixer; luces: THREE.Light[] = []; vis: [THREE.Object3D, number[]][] = [];
  color = color; suma = suma; amb = 1; brillan: [THREE.MeshStandardMaterial, number[]][] = []; pisos: THREE.Object3D[] = []; nivel = 0; ojo = new THREE.PerspectiveCamera(); telas: {g: THREE.BufferGeometry; p: Float32Array; v: number}[] = [];
  acumula!: FullScreenQuad; final!: FullScreenQuad; corta!: FullScreenQuad; difumina!: FullScreenQuad; fx: Fx = {}; sol: THREE.DirectionalLight | null = null; nat: ReturnType<typeof naturaleza> | null = null;
  constructor(public d: Datos, public toma: string) {}

  static async carga(lienzo: HTMLCanvasElement, base: string, toma: string, sin: string[] = []) {
    if (!gl) {
      gl = new THREE.WebGLRenderer({canvas: lienzo, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'});
      gl.setPixelRatio(1); gl.setSize(W, H, false); gl.shadowMap.enabled = true; gl.shadowMap.type = THREE.PCFShadowMap; gl.toneMapping = THREE.NoToneMapping; gl.autoClear = false; gl.shadowMap.autoUpdate = false; RectAreaLightUniformsLib.init();
      gl.debug.checkShaderErrors = true; gl.debug.onShaderError = (c, p, v, f) => { throw new Error('un material no se pudo preparar: ' + [c.getProgramInfoLog(p), c.getShaderInfoLog(v), c.getShaderInfoLog(f)].filter(Boolean).join(' | ').slice(0, 900)); };      // mejor fallar que dar por buena una toma vacía
    }
    const bin = async (n: string) => (await fetch(`${base}/${n}`)).arrayBuffer();
    const [d, cielo, lut, g] = await Promise.all([fetch(`${base}/${toma}.json`).then((r) => r.json()), bin(`${toma}_cielo.bin`), bin('lut.bin'), new GLTFLoader().loadAsync(`${base}/${toma}.glb`)]);
    const m = new Motor(d, toma), s = m.escena; m.fx = {...(d.fx ?? {})}; for (const q of sin) delete (m.fx as any)[q]; const nb = m.fx.niebla; s.add(g.scene);
    const eq = new THREE.DataTexture(new Uint16Array(cielo), Math.sqrt(cielo.byteLength / 4), Math.sqrt(cielo.byteLength / 16), THREE.RGBAFormat, THREE.HalfFloatType); eq.mapping = THREE.EquirectangularReflectionMapping; eq.minFilter = eq.magFilter = THREE.LinearFilter; eq.wrapS = THREE.RepeatWrapping; eq.needsUpdate = true;
    s.background = d.fondo ? new THREE.Color(...(d.fondo as [number, number, number])) : eq; const pm = new THREE.PMREMGenerator(gl); s.environment = pm.fromEquirectangular(eq).texture; pm.dispose(); m.amb = d.fondo ? 0.6 : 1; comun.esp.value = d.fondo ? 0.35 : 1; s.environmentIntensity = m.amb;      // dentro de un cuarto las paredes tapan parte de la luz del cielo
    g.scene.updateMatrixWorld(true);
    const mallas: [THREE.Mesh, any][] = []; g.scene.traverse((o) => { if (o instanceof THREE.Mesh) mallas.push([o, {...(o.parent?.userData ?? {}), ...o.userData}]); if (o.userData.vis && d.vis[o.userData.vis]) m.vis.push([o, d.vis[o.userData.vis]]); });
    const hechos = new Map<string, THREE.Material>(), caja = new THREE.Box3(), tam = new THREE.Vector3();
    for (const [o, U] of mallas) {
      const M = o.material as THREE.MeshStandardMaterial, X = JSON.parse(M.userData.tv ?? '{}'); for (const q of sin) delete X[q]; if (o instanceof THREE.SkinnedMesh) o.frustumCulled = false;
      o.castShadow = !U.sinsombra && !X.borde && M.opacity >= 1 && !(M.emissiveIntensity > 0 && M.emissive.getHex() !== 0 && !X.grad && !X.emian); o.receiveShadow = true;
      caja.setFromObject(o).getSize(tam); const espejo = !X.olas && (!!X.mojado || (tam.y < 0.2 && tam.x * tam.z > 6 && (M.metalness < 0.5 || !!M.metalnessMap) && (M.roughness <= 0.25 || (!!d.fondo && (M.roughness < 0.75 || !!M.roughnessMap)))));
      if (espejo) { if (!m.pisos.length || tam.x * tam.z > 200) m.nivel = caja.max.y; m.pisos.push(o); }
      const id = M.uuid + (U.sincam ? 'c' : '') + espejo + !!U.tela; let N = hechos.get(id);
      if (!N) {
        if (X.borde) N = borde(X.borde);
        else if (U.sincam) N = new THREE.MeshBasicMaterial({colorWrite: false, depthWrite: false, side: THREE.DoubleSide});
        else { const q = M.clone(); for (const t of [q.map, q.normalMap, q.roughnessMap]) if (t) t.anisotropy = 8; viste(q, X, espejo, !!U.tela); N = q; }
        if (X.emian && d.brillo?.[X.emian]) m.brillan.push([N as THREE.MeshStandardMaterial, d.brillo[X.emian]]);
        hechos.set(id, N);
      }
      o.material = N;
      if (U.tela) {
        const T = d.telas!.find((t: any) => t.n === U.tela)!, p = new Float32Array(await bin(`${toma}_${T.n}.bin`)), G = new THREE.BufferGeometry(); G.setIndex(T.i); G.setAttribute('position', new THREE.BufferAttribute(p.slice(0, T.v * 3), 3)); G.setAttribute('reposo', new THREE.BufferAttribute(p.slice(0, T.v * 3), 3));
        (N as THREE.MeshStandardMaterial).side = THREE.DoubleSide; const t = new THREE.Mesh(G, N); t.castShadow = t.receiveShadow = true; t.frustumCulled = false; s.add(t); o.visible = false; m.telas.push({g: G, p, v: T.v * 3});
      }
    }
    m.mezcla = new THREE.AnimationMixer(g.scene); for (const c of g.animations) m.mezcla.clipAction(c).play();
    // cada sombra ocupa una textura y la tarjeta solo admite 16 por material: seis sombras por toma como mucho y, de punto, tres (cada una dibuja la escena seis veces).
    // se quedan el sol, los focos y las luces de punto que más se notan (energía entre distancia a la cámara al cuadrado); las demás alumbran sin sombra
    const ojo = d.camara[d.camara.length >> 1].m as number[], peso = (l: any) => { const M = l.m?.[l.m.length >> 1] as number[] | undefined; return Math.max(l.energia, ...(l.e ?? [])) / Math.max(1, M ? (M[12] - ojo[12]) ** 2 + (M[13] - ojo[13]) ** 2 + (M[14] - ojo[14]) ** 2 : 1); };
    // una luz que nunca enciende solo gasta. Las de punto son lo más caro de dibujar, con o sin sombra: si hay más de ocho, se unen las vecinas que no cambian (suman su energía y quedan donde estaba la más fuerte: en medio podrían caer pegadas a una pared y dejar una mancha)
    d.luces = (d.luces as any[]).filter((l) => (l.e?.length ? Math.max(...l.e) : l.energia) > 0);
    const igual = (v: number[][]) => v.every((x) => x.every((n, i) => Math.abs(n - v[0][i]) < 1e-4)), fija = (l: any) => l.tipo === 'POINT' && l.m?.length && igual(l.m) && igual(l.c) && igual(l.e.map((x: number) => [x]));
    const pt = d.luces.filter((l: any) => l.tipo === 'POINT').length, quietas = d.luces.filter(fija); let sobran = pt - 8;
    const lejos = (l: any) => Math.hypot(l.m[0][12], l.m[0][14]);
    for (; sobran > 0 && quietas.length > 1; sobran--) {
      let mejor = Infinity, A: any, B: any;
      for (let i = 0; i < quietas.length; i++) for (let j = i + 1; j < quietas.length; j++) {
        const a = quietas[i], b = quietas[j], x = a.m[0], y = b.m[0], q = Math.hypot(x[12] - y[12], x[13] - y[13], x[14] - y[14]) * ((lejos(a) > 4) === (lejos(b) > 4) ? 1 : 4) * Math.sqrt(Math.min(a.e[0], b.e[0])) / (1 + 0.05 * Math.min(lejos(a), lejos(b)));
        if (q < mejor) { mejor = q; A = a; B = b; }
      }
      const e = A.e[0] + B.e[0], k = B.e[0] / e, M = (A.e[0] >= B.e[0] ? A : B).m[0], C = A.c[0].map((x: number, i: number) => x + (B.c[0][i] - x) * k);
      Object.assign(A, {energia: e, e: A.e.map(() => e), m: A.m.map(() => M), c: A.c.map(() => C), color: C, radio: Math.max(A.radio, B.radio), sombra: A.sombra || B.sombra}); quietas.splice(quietas.indexOf(B), 1); d.luces.splice(d.luces.indexOf(B), 1);
    }
    const orden = ['SUN', 'SPOT', 'POINT'].flatMap((t) => (d.luces as any[]).filter((l) => l.tipo === t && l.sombra).sort((x, y) => peso(y) - peso(x)).slice(0, t === 'POINT' ? 3 : 6)), conSombra = new Set<any>(orden.slice(0, 6));
    for (const l of d.luces as Luz[]) {
      const c = new THREE.Color(l.color[0], l.color[1], l.color[2]); let q: THREE.Light;
      if (l.tipo === 'SUN') { const x = new THREE.DirectionalLight(c, l.energia), k = x.shadow.camera; x.shadow.mapSize.set(4096, 4096); k.left = k.bottom = -13; k.right = k.top = 13; k.near = 1; k.far = 80; x.shadow.bias = -0.0002; x.shadow.normalBias = 0.012; q = x; s.add(x.target); }
      else if (l.tipo === 'SPOT') { const x = new THREE.SpotLight(c, l.energia / (4 * Math.PI), 0, l.cono / 2, l.suave, 2); x.shadow.mapSize.set(2048, 2048); x.shadow.camera.near = 0.05; x.shadow.camera.far = 12; x.shadow.bias = -0.0003; x.shadow.normalBias = 0.008; q = x; s.add(x.target); }
      else if (l.tipo === 'POINT') { const x = new THREE.PointLight(c, l.energia / (4 * Math.PI), 0, 2); x.shadow.mapSize.set(1024, 1024); x.shadow.camera.near = 0.05; x.shadow.camera.far = 12; x.shadow.bias = -0.001; x.shadow.normalBias = 0.01; q = x; }
      else q = new THREE.RectAreaLight(c, l.energia / (Math.PI * l.tam * l.tam), l.tam, l.tam);
      if (!(q instanceof THREE.RectAreaLight)) q.castShadow = l.sombra && conSombra.has(l);
      m.luces.push(q); s.add(q);
    }
    m.sol = (m.luces.find((l) => l instanceof THREE.DirectionalLight && l.castShadow) as THREE.DirectionalLight) ?? null; const nl = m.luces.filter((l) => l instanceof THREE.SpotLight || l instanceof THREE.PointLight).length, nL = Math.min(8, nl);
    m.acumula = new FullScreenQuad(new THREE.ShaderMaterial({depthTest: false, depthWrite: false, transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, uniforms: {c: {value: m.color.texture}, z: {value: m.color.depthTexture}, peso: {value: 1}, giro: {value: 0}, inv: {value: new THREE.Matrix4()}, pr: {value: new THREE.Vector2()}, tvR: {value: nb ? ruido() : null}, seg: comun.seg, mC: {value: new THREE.Matrix4()}, sD: {value: new THREE.Vector3()}, sC: {value: new THREE.Color(0, 0, 0)}, sM: {value: new THREE.Matrix4()}, sT: {value: null}, lP: {value: Array.from({length: 8}, () => new THREE.Vector3())}, lC: {value: Array.from({length: 8}, () => new THREE.Color(0, 0, 0))}, lD: {value: Array.from({length: 8}, () => new THREE.Vector4(0, 0, 0, -2))}}, vertexShader: VERT,
      fragmentShader: `varying vec2 u; uniform sampler2D c, z; uniform float peso, giro; uniform mat4 inv; uniform vec2 pr;
          ${nb ? `uniform mediump sampler3D tvR; uniform float seg; uniform mat4 mC, sM; uniform vec3 sD, sC, lP[8], lC[8]; uniform vec4 lD[8]; ${m.sol ? 'uniform highp sampler2DShadow sT;' : ''}
          vec4 aire(vec3 p, float j){ vec3 o = mC[3].xyz, d = normalize(mat3(mC) * p), L = vec3(0.); float D = min(length(p), 70.), T = 1., an = 0., c = dot(d, sD), f = .08 * .75 / pow(1.25 - c, 1.5) + .02;
            for (int i = 0; i < 8; i++) { float b = (float(i) + 1.) / 8.; b = D * b * b; float dt = b - an; vec3 q = o + d * (an + dt * j); an = b;
              float n = ${F(nb.dens)} * exp(-max(0., q.y - ${F(nb.alto)}) * ${F(nb.caida)}) * clamp(.5 + 1.6 * texture(tvR, (q * vec3(.35, .6, .35) + vec3(seg * .12, 0., seg * .05)) / 32. * 2.).r, .05, 1.6); vec3 l = ${V3(nb.col)};
              ${m.sol ? 'vec4 h = sM * vec4(q, 1.); h.xyz /= h.w; float so = all(greaterThan(h.xyz, vec3(0.))) && all(lessThan(h.xyz, vec3(1.))) ? texture(sT, vec3(h.xy, h.z - .0005)) : 1.; l += sC * f * so;' : ''}
              for (int k = 0; k < ${nL}; k++) { vec3 v = lP[k] - q; float r2 = dot(v, v) + .03; l += lC[k] * .08 / r2 * smoothstep(lD[k].w, lD[k].w + .12, dot(-v / sqrt(r2), lD[k].xyz)); }
              float e = exp(-n * dt); L += T * (1. - e) * l * ${F(nb.luz)}; T *= e; }
            return vec4(L, T); }` : ''}
          vec3 P(vec2 q){ vec4 p = inv * vec4(vec3(q, texture2D(z, q).r) * 2. - 1., 1.); return p.xyz / p.w; }
      void main(){
        vec3 p = P(u); float ao = 1.;
        if (p.z > -60.) {
          vec2 e = 1. / vec2(${W}., ${H}.); vec3 a = P(u + vec2(e.x, 0.)) - p, b = p - P(u - vec2(e.x, 0.)), k = P(u + vec2(0., e.y)) - p, l = p - P(u - vec2(0., e.y));
          vec3 n = normalize(cross(abs(a.z) < abs(b.z) ? a : b, abs(k.z) < abs(l.z) ? k : l));
          float r = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) + giro, oc = 0.;
          for (int i = 0; i < 6; i++) { float t = 6.2831853 * (r + float(i) * .381966), d = .45 * (float(i) + fract(r * 7.)) / 6.; vec3 q = P(u + vec2(cos(t), sin(t)) * d * pr / max(.2, -p.z)) - p; float L = length(q) + 1e-4; oc += max(0., dot(n, q / L) - .08) * smoothstep(.6, .15, L); }
          ao = 1. - .75 * min(1., oc / 6. * 1.6);
        }
        vec3 C = min(texture2D(c, u).rgb, vec3(60.)) * ao; ${nb ? 'vec4 A = aire(p, fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))) + giro)); C = C * A.a + A.rgb;' : ''} gl_FragColor = vec4(C * peso, peso); }`}));
    if (d.naturaleza?.length) { const e = d.camara[d.camara.length >> 1].m as number[]; m.nat = naturaleza(d.naturaleza, {fps: 30, f0: d.f0, cuadros: d.camara.length, ojo: new THREE.Vector3(e[12], e[13], e[14]), material: (n, base, tv = {}) => { const q = new THREE.MeshStandardMaterial(base); q.name = n; viste(q, tv, false, false); return q; }}); s.add(m.nat.grupo); }
    const t3 = new THREE.Data3DTexture(new Uint8Array(lut), 48, 48, 48); t3.format = THREE.RGBAFormat; t3.minFilter = t3.magFilter = THREE.LinearFilter; t3.needsUpdate = true;
    m.final = new FullScreenQuad(new THREE.ShaderMaterial({depthTest: false, uniforms: {c: {value: m.suma.texture}, l: {value: t3}, b0: {value: null}, b1: {value: null}, b2: {value: null}, b3: {value: null}, cu: {value: 0}}, vertexShader: VERT, fragmentShader: `varying vec2 u; uniform float cu; uniform sampler2D c, b0, b1, b2, b3; uniform mediump sampler3D l; float az(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
 void main(){ vec3 co = texture2D(c, u).rgb; ${m.fx.resplandor ? `co += ${F(m.fx.resplandor)} * (texture2D(b0, u).rgb * .4 + texture2D(b1, u).rgb * .3 + texture2D(b2, u).rgb * .2 + texture2D(b3, u).rgb * .1);` : ''} ${m.fx.vineta ? `co *= 1. - ${F(m.fx.vineta)} * smoothstep(.35, 1.05, length((u - .5) * vec2(1.15, 1.45)));` : ''} vec3 x = clamp((log2(max(co, 1e-6)) + 12.) / 18., 0., 1.); gl_FragColor = vec4(texture(l, x * 47. / 48. + .5 / 48.).rgb, 1.); ${m.fx.grano ? `float gr = az(gl_FragCoord.xy + cu * 17.13) + az(gl_FragCoord.xy * 1.37 + cu * 5.7 + 91.) - 1., lu = dot(gl_FragColor.rgb, vec3(.3, .6, .1)); gl_FragColor.rgb += gr * ${F(m.fx.grano)} * (1. - .6 * lu);` : ''} }`}));
    m.corta = new FullScreenQuad(new THREE.ShaderMaterial({depthTest: false, uniforms: {c: {value: m.suma.texture}}, vertexShader: VERT, fragmentShader: `uniform sampler2D c; void main(){ ivec2 q = ivec2(gl_FragCoord.xy) * 4; vec3 s = vec3(0.); for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) { vec3 x = min(texelFetch(c, q + ivec2(i, j), 0).rgb, vec3(12.)); float l = max(x.r, max(x.g, x.b)); s += x * max(0., l - ${F(m.fx.umbral ?? 1)}) / max(l, 1e-4); } gl_FragColor = vec4(s / 16., 1.); }`}));
    m.difumina = new FullScreenQuad(new THREE.ShaderMaterial({depthTest: false, uniforms: {c: {value: null}, p: {value: new THREE.Vector2()}}, vertexShader: VERT, fragmentShader: `varying vec2 u; uniform sampler2D c; uniform vec2 p; void main(){ vec3 s = vec3(0.); float t = 0.; for (int i = -6; i <= 6; i++) { float w = exp(-float(i * i) / 14.); s += texture2D(c, u + p * float(i)).rgb * w; t += w; } gl_FragColor = vec4(s / t, 1.); }`}));
    return m;
  }

  suelta() {
    const ve = (M: any) => { for (const v of Object.values(M)) if (v instanceof THREE.Texture) v.dispose(); M.dispose(); };
    this.escena.traverse((o: any) => { o.geometry?.dispose(); if (o.material) ve(o.material); o.skeleton?.dispose?.(); if (o.isLight) o.dispose?.(); });
    (this.escena.background as any)?.dispose?.(); this.escena.environment?.dispose(); for (const q of [this.acumula, this.final, this.corta, this.difumina]) { (q.material as THREE.Material).dispose(); q.dispose(); }
  }

  dibuja(k: number, N: number) {
    const g = gl!, d = this.d, M0 = new THREE.Matrix4(), M1 = new THREE.Matrix4(), p0 = new THREE.Vector3(), p1 = new THREE.Vector3(), q0 = new THREE.Quaternion(), q1 = new THREE.Quaternion(), e = new THREE.Vector3(), u = this.acumula.material as THREE.ShaderMaterial;
    const entre = (a: number[], b: number[], t: number) => { M0.fromArray(a).decompose(p0, q0, e); M1.fromArray(b).decompose(p1, q1, e); p0.lerp(p1, t); q0.slerp(q1, t); };
    for (const [o, v] of this.vis) o.visible = !!v[k];
    comun.hayEsp.value = this.pisos.length ? 1 : 0; comun.espejo.value = reflejo.texture; const fondo = this.escena.background;
    g.setRenderTarget(this.suma); g.setClearColor(0, 0); g.clear();
    for (let i = 0; i < N; i++) {
      const t = Math.max(0, k + OBTURADOR * ((i + 0.5) / N - 0.5)), a = Math.floor(t), r = t - a, c0 = d.camara[a], c1 = d.camara[a + 1], mz = (x: number, y: number) => x + (y - x) * r;
      const h2 = halton(i + 1, 2), h3 = halton(i + 1, 3), h5 = halton(i + 1, 5), h7 = halton(i + 1, 7), ra = Math.sqrt(h5), an = 2 * Math.PI * h7, dx = ra * Math.cos(an), dy = ra * Math.sin(an);
      comun.seg.value = (d.f0 - 1 + t) / 30; this.nat?.actualiza(comun.seg.value); this.mezcla.setTime(t / 30); for (const [M, v] of this.brillan) M.emissiveIntensity = mz(v[a], v[a + 1]);
      if (d.cielo?.length) { this.escena.backgroundIntensity = mz(d.cielo[a], d.cielo[a + 1]); this.escena.environmentIntensity = this.amb * this.escena.backgroundIntensity; }
      for (const T of this.telas) { const A = T.g.attributes.position as THREE.BufferAttribute, q = A.array as Float32Array, o0 = a * T.v, o1 = Math.min(a + 1, T.p.length / T.v - 1) * T.v; for (let z = 0; z < T.v; z++) q[z] = T.p[o0 + z] + (T.p[o1 + z] - T.p[o0 + z]) * r; A.needsUpdate = true; T.g.computeVertexNormals(); }
      this.luces.forEach((l, j) => {
        const D = d.luces[j]; entre(D.m[a], D.m[a + 1], r); l.color.setRGB(mz(D.c[a][0], D.c[a + 1][0]), mz(D.c[a][1], D.c[a + 1][1]), mz(D.c[a][2], D.c[a + 1][2])); l.intensity = mz(D.e[a], D.e[a + 1]) * (l instanceof THREE.DirectionalLight ? 1 : l instanceof THREE.RectAreaLight ? 1 / (Math.PI * D.tam * D.tam) : 1 / (4 * Math.PI)); const X = new THREE.Vector3(1, 0, 0).applyQuaternion(q0), Y = new THREE.Vector3(0, 1, 0).applyQuaternion(q0), Z = new THREE.Vector3(0, 0, 1).applyQuaternion(q0);
        if (l instanceof THREE.DirectionalLight) { const R = Math.tan(D.angulo / 2); l.target.position.set(0, 0, -1); l.position.copy(Z).addScaledVector(X, R * dx).addScaledVector(Y, R * dy).normalize().multiplyScalar(40).add(l.target.position); l.target.updateMatrixWorld(); }
        else { l.position.copy(p0); l.quaternion.copy(q0); if (l instanceof THREE.SpotLight) { l.position.addScaledVector(X, D.radio * dx).addScaledVector(Y, D.radio * dy); l.target.position.copy(p0).addScaledVector(Z, -1.2); l.target.updateMatrixWorld(); } else if (l instanceof THREE.PointLight) l.position.addScaledVector(new THREE.Vector3(1, 0, 0), D.radio * dx).addScaledVector(new THREE.Vector3(0, 1, 0), D.radio * dy); }
      });
      // cámara: movimiento, borde suave y profundidad de campo (la lente se mueve y el plano de foco queda quieto)
      entre(c0.m, c1.m, r); const L = mz(c0.lente, c1.lente), F = mz(c0.foco, c1.foco), ap = L / 1000 / mz(c0.f, c1.f) / 2, n = 0.03, al = (n * 12) / L, aw = (al * W) / H, lx = ap * dx, ly = ap * dy, jx = ((h2 - 0.5) * 2 * aw) / W, jy = ((h3 - 0.5) * 2 * al) / H, sx = (-lx * n) / F + jx, sy = (-ly * n) / F + jy;
      this.cam.position.copy(p0).add(new THREE.Vector3(lx, ly, 0).applyQuaternion(q0)); this.cam.quaternion.copy(q0); this.cam.updateMatrixWorld();
      this.cam.projectionMatrix.makePerspective(-aw + sx, aw + sx, al + sy, -al + sy, n, 900); this.cam.projectionMatrixInverse.copy(this.cam.projectionMatrix).invert();
      comun.giro.value = i * 0.618034; g.shadowMap.needsUpdate = true;
      if (this.pisos.length && i % 4 === 0) {      // reflejo del piso: la misma escena vista desde debajo del suelo
        const c = this.ojo, S = new THREE.Matrix4().set(1, 0, 0, 0, 0, -1, 0, 2 * this.nivel, 0, 0, 1, 0, 0, 0, 0, 1); c.matrixAutoUpdate = false; c.matrixWorldAutoUpdate = false; c.matrixWorld.copy(S).multiply(this.cam.matrixWorld).multiply(new THREE.Matrix4().makeScale(-1, 1, 1)); c.matrixWorldInverse.copy(c.matrixWorld).invert();
        c.projectionMatrix.makePerspective(-aw * 1.05 - sx, aw * 1.05 - sx, al * 1.05 + sy, -al * 1.05 + sy, n, 900); c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
        // el plano cercano se inclina hasta el suelo: así no se dibuja lo que está debajo (un corte con descarte frena mucho a la GPU de Apple)
        const pl = new THREE.Plane(new THREE.Vector3(0, 1, 0), -this.nivel).applyMatrix4(c.matrixWorldInverse), e4 = c.projectionMatrix.elements, cp = new THREE.Vector4(pl.normal.x, pl.normal.y, pl.normal.z, pl.constant), qv = new THREE.Vector4((Math.sign(cp.x) + e4[8]) / e4[0], (Math.sign(cp.y) + e4[9]) / e4[5], -1, (1 + e4[10]) / e4[14]); cp.multiplyScalar(2 / cp.dot(qv));
        comun.mEsp.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(c.projectionMatrix).multiply(c.matrixWorldInverse);
        e4[2] = cp.x; e4[6] = cp.y; e4[10] = cp.z + 1; e4[14] = cp.w; c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
        for (const o of this.pisos) o.visible = false; this.escena.background = null; comun.hayEsp.value = 0;
        g.setRenderTarget(reflejo); g.setClearColor(0, 0); g.clear(); g.render(this.escena, c);
        for (const o of this.pisos) o.visible = true; this.escena.background = fondo; comun.hayEsp.value = 1;
      }
      g.setRenderTarget(this.color); g.setClearColor(0, 1); g.clear(); g.render(this.escena, this.cam);
      u.uniforms.peso.value = 1 / N; u.uniforms.giro.value = i * 0.618034; u.uniforms.inv.value.copy(this.cam.projectionMatrixInverse); u.uniforms.pr.value.set(n / (2 * aw), n / (2 * al));
      if (this.fx.niebla) {
            const U = u.uniforms; U.mC.value.copy(this.cam.matrixWorld); let j = 0;
            if (this.sol?.shadow.map) { U.sD.value.copy(this.sol.position).sub(this.sol.target.position).normalize(); U.sC.value.copy(this.sol.color).multiplyScalar(this.sol.intensity); U.sM.value.copy(this.sol.shadow.matrix); U.sT.value = this.sol.shadow.map.depthTexture; }
            for (const l of this.luces) if (j < 8 && (l instanceof THREE.SpotLight || l instanceof THREE.PointLight)) { U.lP.value[j].copy(l.position); U.lC.value[j].copy(l.color).multiplyScalar(l.intensity); if (l instanceof THREE.SpotLight) { const v = l.target.position.clone().sub(l.position).normalize(); U.lD.value[j].set(v.x, v.y, v.z, Math.cos(l.angle)); } else U.lD.value[j].set(0, 0, 0, -2); j++; }
          }
          g.setRenderTarget(this.suma); this.acumula.render(g);
    }
    const fu = (this.final.material as THREE.ShaderMaterial).uniforms; fu.cu.value = d.f0 + k;
        if (this.fx.resplandor) {
          brillos ??= [4, 8, 16, 32].map((q) => [0, 1].map(() => new THREE.WebGLRenderTarget(Math.round(W / q), Math.round(H / q), HF))); const D = (this.difumina.material as THREE.ShaderMaterial).uniforms;
          g.setRenderTarget(brillos[0][0]); this.corta.render(g);
          brillos.forEach(([a, b], j) => { D.c.value = j ? brillos![j - 1][0].texture : a.texture; D.p.value.set(1 / a.width, 0); g.setRenderTarget(b); this.difumina.render(g); D.c.value = b.texture; D.p.value.set(0, 1 / a.height); g.setRenderTarget(a); this.difumina.render(g); fu['b' + j].value = a.texture; });
        }
        g.setRenderTarget(null); this.final.render(g); const x = g.getContext(); x.readPixels(0, 0, 1, 1, x.RGBA, x.UNSIGNED_BYTE, new Uint8Array(4));
  }
}
