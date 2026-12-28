// node src/revisa.mjs carpeta : arma la obra (obra.js + notas.json) sin dibujarla y dice qué falla. Escribe un JSON {problemas, medidas}.
import fs from 'node:fs';
import vm from 'node:vm';
import * as THREE from 'three';
import {ALTO, ANCHO, ALTURA, ETAPAS, FOV, RADIO, arma} from './kit.mjs';

const d = process.argv[2] ?? '.', problemas = [], di = (mal, t) => { if (mal) problemas.push(t); return mal; }, r2 = (x) => Math.round(x * 100) / 100;
const sale = (medidas = {}) => { console.log(JSON.stringify({problemas, medidas})); process.exit(0); };
let codigo; try { codigo = fs.readFileSync(d + '/obra.js', 'utf8'); } catch { di(1, 'Falta obra.js'); sale(); }
const datos = JSON.parse(fs.readFileSync(d + '/notas.json', 'utf8')), limpio = codigo.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*/g, '');
const malo = limpio.match(/\b(window|document|globalThis|self|process|require|import|fetch|XMLHttpRequest|WebSocket|Worker|eval|Function|constructor|__proto__|localStorage|Date|performance|setTimeout|setInterval)\b|Math\s*\.\s*random|#\s*include/);
if (malo) { di(1, `No se permite «${malo[0]}» en la obra. Para el azar usa K.r().`); sale(); }

let K; try {
  K = arma(codigo, datos, (c, k, T) => vm.runInNewContext(`(function (K, THREE) { "use strict";${c}\n})`, {Math, Array, Object, Map, Set, Number, JSON, console: {log() {}}}, {filename: 'obra.js', timeout: 20000})(k, T));
} catch (e) { const l = String(e.stack).match(/obra\.js:(\d+)/); di(1, `obra.js falla${l ? ' en la línea ' + l[1] : ''}: ${e.message}`); sale(); }

// ---------- piezas
const P = K.piezas, C = P.map((p) => K.caja3(p)), R = K.sueloQ.radio, foso = K.sueloQ.foso, nom = (i) => `${P[i].g.slice(0, 18)} (${P[i].m}, etapa ${P[i].etapa + 1}) en ${P[i].p.map(r2).join(', ')}`, lista = (v) => v.slice(0, 6).map(nom).join(' · ');
di(P.length < 450, `Solo hay ${P.length} piezas: mínimo 450 (lo bueno está entre 700 y 1800).`); di(P.length > 3500, `Hay ${P.length} piezas: máximo 3500.`);
const porEtapa = Array.from({length: ETAPAS + 1}, (_, e) => P.filter((p) => p.etapa === e).length), flojas = porEtapa.slice(0, ETAPAS).map((n, e) => n < 20 ? e + 1 : 0).filter(Boolean); di(flojas.length, `Etapas con menos de 20 piezas: ${flojas.join(', ')}.`); di(!porEtapa[ETAPAS], 'Falta el remate: K.remate() y la pieza que cae con el acorde final.');
const N = K.notas.filter((n) => !K.primeras.includes(n.t)), con = N.filter((n) => K.usadas.has(n.t)).length / N.length; di(con < .9, `Solo el ${Math.round(con * 100)}% de las notas tiene una pieza que cae; mínimo 90%. Las etapas con más notas necesitan más piezas (notas por etapa: ${K.et.map((_, e) => K.notas.filter((n) => n.etapa === e).length).join(', ')}).`);
const fuera = P.map((_, i) => i).filter((i) => { const b = C[i]; return Math.max(Math.hypot(b.min.x, b.min.z), Math.hypot(b.max.x, b.max.z), Math.hypot(b.min.x, b.max.z), Math.hypot(b.max.x, b.min.z)) > RADIO + 1.2 || b.max.y > ALTO || b.min.y < -1.3; }); di(fuera.length, `${fuera.length} piezas se salen del lugar (radio ${RADIO}, altura ${ALTO}): ${lista(fuera)}`);
// apoyo: cada pieza toca el suelo o algo que ya estaba (o que cae con ella)
const toca = (a, b, m) => a.min.x < b.max.x + m && a.max.x > b.min.x - m && a.min.y < b.max.y + m && a.max.y > b.min.y - m && a.min.z < b.max.z + m && a.max.z > b.min.z - m;
const enSuelo = (i) => { const p = P[i].p, h = Math.hypot(p[0], p[2]); return C[i].min.y < .08 && h < R + .1 || foso && C[i].min.y < 0 && h > foso[0] && h < foso[1]; };
const sueltas = P.map((_, i) => i).filter((i) => !P[i].libre && !enSuelo(i) && !P.some((q, j) => j !== i && q.cae <= P[i].cae + .3 && toca(C[i], C[j], .05))); di(sueltas.length, `${sueltas.length} piezas quedan flotando (no tocan el suelo ni otra pieza ya puesta): ${lista(sueltas)}`);
const enAgua = foso ? P.map((_, i) => i).filter((i) => { const h = Math.hypot(P[i].p[0], P[i].p[2]); return enSuelo(i) && C[i].min.y > -.02 && C[i].min.y < .05 && h > foso[0] + .25 && h < foso[1] - .2 && P[i].m !== 'madera'; }) : []; di(enAgua.length > 3, `${enAgua.length} piezas están puestas sobre el agua del foso: ${lista(enAgua)}`);
const vistas = new Set(), dobles = P.map((_, i) => i).filter((i) => { const k = P[i].g + P[i].p.map((x) => x.toFixed(2)) + P[i].ry.toFixed(2) + P[i].rot; if (vistas.has(k)) return true; vistas.add(k); return false; }); di(dobles.length, `${dobles.length} piezas repetidas en el mismo sitio (parpadean): ${lista(dobles)}`);
// misterio: al principio no se ve mucho de la obra
const alto0 = Math.max(0, ...P.map((p, i) => p.etapa === 0 ? C[i].max.y : 0)); di(alto0 > K.alto * .3, `La etapa 1 llega a ${r2(alto0)} de alto (la obra mide ${r2(K.alto)}): al principio no debe notarse qué es; quédate por debajo del 30%.`);
di(K.alto < 5, `La obra solo mide ${r2(K.alto)} de alto: mínimo 5.`);

// ---------- cámara
const dt = 1 / 30, n = Math.floor((K.fin + 3) / dt), cam = Array.from({length: n}, (_, i) => K.camaraEn(i * dt)), acel = (k) => { let m = 0, en = 0; for (let i = 2; i < n; i++) { const a = Math.abs(cam[i][k] - 2 * cam[i - 1][k] + cam[i - 2][k]) / dt / dt; if (a > m) { m = a; en = i * dt; } } return [m, en]; };
const [ag, eg] = acel(0), [ae, ee] = acel(1), [ad, ed] = acel(2), giro = cam.slice(1).reduce((s, c, i) => s + Math.abs(c[0] - cam[i][0]), 0);
di(ag > 20, `La cámara gira de golpe en el segundo ${r2(eg)}: aceleración ${r2(ag)}, máximo 20. Separa esas claves o reduce el cambio.`); di(ae > 20, `La cámara sube o baja de golpe en el segundo ${r2(ee)}: ${r2(ae)}, máximo 20.`); di(ad > 14, `La cámara se acerca o se aleja de golpe en el segundo ${r2(ed)}: ${r2(ad)}, máximo 14.`); di(giro < 360, `La cámara solo gira ${Math.round(giro)}° en todo el video: mínimo 360, desde varios ángulos.`);
di(cam.some((c) => c[1] < 3 || c[1] > 72), 'La elevación de la cámara va de 3 a 72 grados.'); di(cam.some((c) => c[2] < 11 || c[2] > 50), 'La distancia de la cámara va de 11 a 50.');
const V = new THREE.PerspectiveCamera(FOV, ANCHO / ALTURA, 1, 420), pon = (t) => { const o = K.ojo(t); V.position.copy(o.ojo); V.lookAt(o.mira); V.updateMatrixWorld(); V.updateProjectionMatrix(); return o.ojo; }, v = new THREE.Vector3();
let choca = -1; for (let t = 0; t < K.fin + 3 && choca < 0; t += .25) { const o = pon(t); if (C.some((b, i) => P[i].cae < t && b.distanceToPoint(o) < 1.6)) choca = t; } di(choca >= 0, `La cámara pasa pegada a una pieza en el segundo ${r2(choca)}: aléjala.`);
// ¿se ve caer la pieza de cada nota?
let vis = 0, tot = 0; const ciegas = [], ray = new THREE.Ray(), h = new THREE.Vector3(); for (const t of K.usadas) {
  const o = pon(t), aqui = P.map((_, i) => i).filter((i) => P[i].nota === t), ya = P.map((_, i) => i).filter((i) => P[i].cae <= t && P[i].esc[0] && !['tela', 'hoja'].includes(P[i].m)); tot++;
  const ok = aqui.some((i) => { C[i].getCenter(h); v.copy(h).project(V); if (Math.abs(v.x) > .96 || v.y > .94 || v.y < -.80) return false; const l = o.distanceTo(h); ray.origin.copy(o); ray.direction.copy(h).sub(o).normalize(); const q = new THREE.Vector3(); return !ya.some((j) => j !== i && P[j].nota !== t && ray.intersectBox(C[j], q) && q.distanceTo(o) < l - .7); });
  if (ok) vis++; else ciegas.push(t);
}
const gc = []; for (const t of ciegas) { const u = gc[gc.length - 1]; if (u && t - u[1] < 1.6) { u[1] = t; u[2]++; } else gc.push([t, t, 1]); } gc.sort((a, b) => b[2] - a[2]);
di(vis / tot < .8, `Solo se ve caer la pieza en el ${Math.round(vis / tot * 100)}% de las notas (mínimo 80%): caen detrás de algo o fuera del cuadro. Peores tramos: ${gc.slice(0, 4).map((x) => `${r2(x[0])}-${r2(x[1])} s (etapa ${K.et.filter((e) => e <= x[0] + .02).length})`).join(', ')}.`);
// el final: la obra completa, grande y dentro del cuadro
pon(K.fin + 1.5); let x0 = 9, x1 = -9, y0 = 9, y1 = -9, l0 = 0; for (const b of C) for (let k = 0; k < 8; k++) { v.set(k & 1 ? b.max.x : b.min.x, k & 2 ? b.max.y : b.min.y, k & 4 ? b.max.z : b.min.z).project(V); l0 = Math.max(l0, Math.abs(v.x)); if (b.max.y > 2.4) { x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); } y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); }
di(x0 < -1.02 || x1 > 1.02 || l0 > 1.5 || y1 > .82 || y0 < -.98, `En el final la obra no cabe en el cuadro (de ${r2(x0)} a ${r2(x1)} a lo ancho, de ${r2(y0)} a ${r2(y1)} a lo alto; el cuadro va de -1 a 1 y arriba hay que dejar cielo desde 0.8; lo bajo de la orilla puede salirse hasta 1.5 y llega a ${r2(l0)}): aleja la cámara o muévela.`); di(x1 - x0 < 1.1 && y1 - y0 < .9, `En el final la obra se ve chica (ocupa ${Math.round((x1 - x0) * 50)}% del ancho): acércala.`);
// en el mundo de islas: hacia dónde mira la isla para que ninguna vecina se meta entre la cámara y la obra
let giroIsla = 0; if (fs.existsSync(d + '/mundo.json')) {
  const Mu = JSON.parse(fs.readFileSync(d + '/mundo.json', 'utf8')), yo = Mu.lotes[Mu.lote], S = yo.suelo ?? {}, ojos = Array.from({length: Math.floor((K.fin + 3) * 2)}, (_, i) => K.ojo(i / 2)); di(K.sueloQ.mar, 'El mundo es de islas flotantes: K.suelo no lleva mar.');
  di(S.tipo && (S.tipo !== K.sueloQ.tipo || JSON.stringify(S.foso ?? null) !== JSON.stringify(K.sueloQ.foso) || S.radio !== K.sueloQ.radio), `El suelo de esta isla es ${JSON.stringify(S)}: úsalo tal cual en K.suelo.`);
  const tapa = (g) => { const s = Math.sin(g), c = Math.cos(g); let mal = 0; for (const {ojo: o, mira: m} of ojos) mal += Mu.lotes.some((l, j) => { if (j === Mu.lote) return false; const h = j < Mu.hechas ? 14.5 : .8, dx = l.pos[0] - yo.pos[0], dy = l.pos[1] - yo.pos[1], dz = l.pos[2] - yo.pos[2]; for (let k = 0; k <= 24; k++) { const u = 1 - k / 30, x = (o.x * c + o.z * s) * u - dx, z = (-o.x * s + o.z * c) * u - dz, y = m.y + (o.y - m.y) * u - dy; if (Math.hypot(x, z) < 8 && y < h + 1 && y > -6) return true; } return false; }) ? 1 : 0; return mal / ojos.length; };
  let mejor = 9; for (let k = 0; k < 72 && mejor > 0; k++) { const v = tapa(k * Math.PI / 36); if (v < mejor) { mejor = v; giroIsla = k * 5; } }
  di(mejor > .02, `Una isla vecina tapa la obra el ${Math.round(mejor * 100)}% del video, aun girando la isla: acerca la cámara o súbela en las tomas alejadas (más de 30 de distancia).`);
}
sale({giro: giroIsla, piezas: P.length, por_etapa: porEtapa, notas: K.notas.length, notas_con_pieza: r2(con), notas_a_la_vista: r2(vis / tot), alto: r2(K.alto), alto_etapa_1: r2(alto0), giro_total: Math.round(giro), acel_giro: r2(ag), acel_altura: r2(ae), acel_distancia: r2(ad), golpe: r2(K.golpe), final: [x0, x1, y0, y1].map(r2), vivas: P.filter((p) => p.anima).length});
