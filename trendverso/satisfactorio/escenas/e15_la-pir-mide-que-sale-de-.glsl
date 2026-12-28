// LA PIRÁMIDE QUE SALE DE LA ARENA: el desierto, el Nilo y el cielo que va de la mañana a la tormenta y a la noche estrellada.
// D(0) = segundos desde el acorde final · D(1) tarde · D(2) tormenta (color) · D(3) atardecer · D(4) noche · D(5) luz de oro · D(6) hasta dónde llega la avenida · D(7) cámara lejos · D(8) fuerza de la tormenta · D(9) cuánto se destapó el templo · D(10) alto de la pirámide · D(11) rayo de luz · D(12) nota alta · D(13) bajo · D(14) desde dónde mira la cámara al final · D(15) luces encendidas
vec3 en_6(int a, int b, int c_, int d, int e, int f){ return mix(mix(mix(mix(mix(hx(a), hx(b), D(1)), hx(c_), D(2)), hx(d), D(3)), hx(e), D(4)), hx(f), D(5)); }
vec3 en_hor(){ return en_6(0xFFE6C0, 0xFFC47C, 0xE89448, 0xFF7C6C, 0x40409C, 0x5A48A8); }
vec3 en_tin(){ vec3 a = mix(vec3(1.), vec3(1.06, .93, .82), D(1)); a = mix(a, vec3(1.02, .80, .60), D(2)); a = mix(a, vec3(.92, .60, .72), D(3)); a = mix(a, vec3(.30, .34, .80), D(4)); return mix(a, vec3(.20, .23, .62), D(5)); }
// el rayo de luz que sale de la punta: se suma sobre lo que haya detrás
vec3 en_rayo(vec3 d){ if (D(11) < .01) return vec3(0.); vec2 o = -vec2(c[4], c[6]), f = d.xz; float l = length(f) + 1e-5, L = length(o); f /= l; float x = dot(o, f), e = abs(o.x * f.y - o.y * f.x); if (x < 0.) return vec3(0.); float y = c[5] + d.y / l * x, h = ss(10.6, 12.5, y), w = .55 + .035 * max(y - 11., 0.) + .10 * sin(T * 9.); float on = .75 + .25 * sin(y * 1.3 - T * 16.);
  return D(11) * h * (vec3(1., .86, .48) * 1.15 * exp(-e * e / (w * w)) * on + vec3(1., .55, .18) * .34 * exp(-e / (w * 3.))); }
vec3 en_suelo(vec3 p){ vec2 q = p.xz; float r = length(q), w = at(-q.y, q.x); if (w < -.70) w += 6.2831853; vec3 ti = en_tin(); float nz = D(15);
  float n = tvn(vec3(q * .33, 3.)), m = tvn(vec3(q * 1.7, 8.)), g = tvn(vec3(q * .085, 5.));
  vec2 aq = abs(q) - 8.; float e = length(max(aq, 0.)) + min(max(aq.x, aq.y), 0.) - 5.; // distancia al centro de la avenida cuadrada
  int z = w < D(16) ? 0 : w < D(17) ? 1 : w < D(18) ? 2 : 3; float ra = -(q.x + 7.), rb = ra > 3. ? ra : ra < -3. ? 0. : (ra + 3.) * (ra + 3.) / 12.;
  float zc = -14.9 + .8 * sin(q.x * .13) - 1.3 * rb, dr = abs(q.y - zc) - 5.7 + .35 * sin(q.x * .9) + .2 * sin(q.x * 2.3 + 1.); vec3 k;
  if (dr < 0.) { mat_ = 2; float o = .5 + .5 * sin(q.y * .8 + .8 * sin(q.x * .4 - T * .3) + T * .2); // el Nilo
    k = mix(en_6(0x1E9AC0, 0x2A94A0, 0x8A7050, 0x9A5A90, 0x1C3480, 0x2A4AA0), en_6(0x52C8DC, 0x6AC4B8, 0xC89A60, 0xE88890, 0x3458B4, 0x4A78D0), o); k = mix(k, en_6(0x7CE4DC, 0x9ADCC0, 0xD8B078, 0xFFA898, 0x4A7CD0, 0x6A9AE0), ss(-1.6, 0., dr) * .8);
    float b = abs(tvn(vec3(q.x * .5 - T * .25, q.y * 1.1, T * .3)) - .5); k += vec3(.15) * ss(.045, .0, b) * mix(1., .4, nz); k += hx(0xFFB04A) * .20 * nz * ss(.55, .75, tvn(vec3(q.x * 2.2, q.y * .8 + T * .4, 4.)));
    float bl = length(q - BOLA.xz), al = exp(-.5 * max(BOLA.y - 1.2, 0.)), e2 = (bl - fract(T * .8) * 3.) / .14; k += vec3(.24) * exp(-e2 * e2) * ss(3., .6, bl) * al; if (dr > -.16) k = mix(k, vec3(.95), .4); }
  else { float ri = .5 + .5 * sin(dot(q, vec2(1.9, 5.2)) + 5. * n + 2.2 * g); mat_ = 6; // arena con ondas del viento
    k = mix(hx(0xE8AE66), hx(0xFBD898), .25 + .5 * n + .25 * ri); k = mix(k, hx(0xF0B070), .45 * ss(.45, .75, g)); k *= .93 + .12 * m;
    float v = ss(2.4 + 1.2 * n, .4, dr); if (v > .02) { k = mix(k, mix(hx(0x5CAE3C), hx(0xA4D450), m), v); if (v > .5) mat_ = 7; }
    if (dr < .28) { mat_ = 4; k = hx(0xD8B07C) * (.8 + .4 * m); }
    float ae = abs(e); bool av = ae < 2.12 && w < D(6);
    if (z == 1) z = q.x > 0. ? 0 : 2;
    if (av) { vec2 lo = abs(q.x) > abs(q.y) ? q.yx : q.xy; vec2 t = lo * vec2(1., 1.); // la avenida: losas, alfombras, mosaico azul
      if (z == 0) { mat_ = 4; vec2 f = fract(t * .95) - .5, i = floor(t * .95); float h = hsh(int(i.x) + 200, int(i.y) + 500); k = mix(hx(0xF6DDB0), hx(0xE2B682), h); if (max(abs(f.x), abs(f.y)) > .465) k *= .66; else if (abs(f.x) + abs(f.y) < .22 && h > .4) k = h > .7 ? hx(0x22B4B8) : hx(0xE8623E); }
      else if (z == 2) { mat_ = 0; float a = t.x * .42, i = floor(a), f = fract(a); int c3 = int(mod(i, 3.)); vec3 a1 = c3 == 0 ? hx(0xC8284A) : c3 == 1 ? hx(0x4A2CA8) : hx(0x0E8A8C), a2 = c3 == 0 ? hx(0xFFC23A) : c3 == 1 ? hx(0xFF7A4A) : hx(0xFFE2A0); float u = (f - .5) * 2.38, s = abs(fract(e * 1.5) - .5) + abs(fract(u * 1.5) - .5); k = mix(a1, a2, ss(.08, .05, abs(s - .5)) + step(s, .22)); if (abs(u) > 1.0 || ae > 1.75) k = a2; if (abs(u) > 1.12) k = hx(0xE8B878) * .8; k *= .90 + .16 * tvn(vec3(q * 26., 1.)); }
      else { vec2 f = fract(t * 1.05) - .5, i = floor(t * 1.05); float h = hsh(int(i.x) + 900, int(i.y) + 300); vec3 mo = mix(hx(0x2A5CC8), hx(0x2E8CD8), h); float d1 = length(f); if (abs(d1 - .30) < .05) mo = hx(0xFFC83A); else if (d1 < .14) mo = hx(0xF0583A); if (max(abs(f.x), abs(f.y)) > .465) mo = hx(0xF0D8A8); float de = ss(.0, .16, D(9) * 1.25 - .55 * n - .5 * m); k = mix(k, mo, de); if (de > .5) mat_ = 4; }
      if (ae > 1.92) { mat_ = 4; k = hx(0xC89A64); } }
    if (av && ae < 2.12) k += hx(0x2AE8D8) * .55 * nz * ss(.10, .0, abs(ae - 1.84)) * (.6 + .4 * sin(w * 24. - T * 5.));
    k *= ti; if (nz > .02) { k = mix(k, vec3(.34, .36, 1.25) * dot(k, vec3(.45, .45, .1)), .60 * D(4)); k += hx(0x3040A0) * .08 * nz; }
    float c0 = length(q - BOLA.xz); k += hx(0xFFA040) * .18 * nz * exp(-c0 * c0 * .10) * exp(-.35 * max(BOLA.y - 1.5, 0.)); }
  if (D(8) > .01) { vec2 s = vec2(dot(q, vec2(.35, .1)) + T * 1.4, dot(q, vec2(-.2, .9))); float a = tvn(vec3(s * vec2(.8, 1.6), T * .6)); k = mix(k, hx(0xF0B468), .70 * D(8) * ss(.42, .75, a)); } // arena que corre a ras del suelo
  if (dr > 0. && D(7) < .5) { float me = 6.2 * D(10) / 11., d2 = max(abs(q.x), abs(q.y)) - me; k *= 1. - .35 * ss(1.4, .0, d2); }
  if (D(0) > 0.) { float o = r - 17. * D(0); k += hx(0xFFD070) * (.75 * exp(-o * o * .22) * exp(-.45 * D(0))) + hx(0xFF9A30) * .75 * ss(0., 1., D(0)) * exp(-r * .11); }
  return k; }
vec3 piso(vec3 p){ vec3 k = en_suelo(p); vec2 cm = vec2(c[4], c[6]); float d = length(p.xz - cm); bool le = d > 42. + 60. * D(7); float f = ss(26. + 74. * D(7) - 16. * D(8), 88. + 300. * D(7) - 40. * D(8), d), nz = max(D(4), .45 * D(3)), g = pow(1. - clamp(c[5] / sqrt(d * d + c[5] * c[5]), 0., 1.), 5.); if (dot(p.xz - cm, BOLA.xz - cm) < 0.) g = 0.;
  k = mix(k, en_hor() * mix(vec3(.60), vec3(.52, .40, .56), nz), f) - f * mix(vec3(.05), vec3(.30, .29, .22), nz) * (le ? .28 : 1.) * (g + .5 * pow(g, 7.) + .6 * pow(g, 12.)) + en_rayo(p - vec3(c[4], c[5], c[6])) * .8;
  k *= 1. - 1.7 * D(7) * (1. - D(7)) * nz * f;
  if (le) { mat_ = 1; k /= .55 + .5 * tvn(p * 13.); } // a lo lejos el suelo no refleja y se funde con el horizonte
  return k; }
float en_dif(float a, float s){ return mod(a - s + 3.14159, 6.28318) - 3.14159; }
vec3 en_pira(vec3 k, vec3 d, float a, float s, float an, float al, vec3 luz, vec3 som){ float x = en_dif(a, s) / an, y = d.y / al; if (y > 0. && y < 1. - abs(x)) { float co = .32 * (1. - y); vec3 c2 = x < co ? luz : som; c2 *= .93 + .07 * step(.5, fract(y * 13.)); if (y > .86) c2 = mix(c2, hx(0xFFC23A), .75); k = mix(c2, en_hor(), .62 * ss(.75, .0, y) + .12); } return k; }
float en_duna(float a, float s, float e){ return .028 + .034 * sin(a * 2. * e + s) * sin(a * 3. + s * 2.) + .018 * sin(a * 7. * e + s * 3.) ; }
vec3 cielo(vec3 d){ float a = at(d.z, d.x), y = max(d.y, 0.), nz = D(4); vec3 ho = en_hor(), me = en_6(0x9CE0F0, 0xFFD69A, 0xD8803C, 0xD8488C, 0x26287C, 0x34308C), ar = en_6(0x2A9CE4, 0x4AA4DC, 0xA85A30, 0x4A2C92, 0x0C1048, 0x141456);
  vec3 k = mix(ho, me, ss(0., .26, y)); k = mix(k, ar, ss(.18, .72, y));
  if (nz > .02) { vec2 g = vec2(a * 34., d.y * 44.), i = floor(g); float h = hsh(int(i.x) + 900, int(i.y) + 4000); if (h > .80) { vec2 o = .3 * (vec2(hsh(int(i.x) + 901, int(i.y) + 31), hsh(int(i.x) + 77, int(i.y) + 57)) * 2. - 1.); k += vec3(1., .95, .85) * nz * ss(.13, .02, length(fract(g) - .5 - o)) * (.55 + .45 * sin(T * 2. + h * 200.)) * ss(.05, .2, y); }
    float vl = dot(d, normalize(vec3(cos(D(14) + 2.2), .55, sin(D(14) + 2.2)))) + .10 * (tvn(d * 4.) - .5); k += nz * exp(-vl * vl * 34.) * mix(hx(0x7A5AE0), hx(0x4AD0E0), tvn(d * 3. + 4.)) * (.18 + .75 * pow(tvn(d * 9.), 2.)) * ss(.05, .3, y);
    float lu = acos(clamp(dot(d, normalize(vec3(cos(D(14) + 2.98), .13, sin(D(14) + 2.98)))), -1., 1.)); k = mix(k, vec3(1., .95, .80) * (.98 - .16 * tvn(d * 9.)), nz * ss(.135, .128, lu)); k += hx(0xFFD8A0) * .26 * nz * exp(-max(lu - .13, 0.) * 7.); }
  float dia = 1. - max(D(2), nz); // sol y nubes finas
  { float s = acos(clamp(dot(d, normalize(vec3(cos(D(14) + 1.0), .52 - .30 * D(1), sin(D(14) + 1.0)))), -1., 1.)); k += (1. - nz) * (1. - .7 * D(8)) * (hx(0xFFF4C0) * 1.2 * ss(.095, .085, s) + hx(0xFFD070) * .5 * exp(-s * 4.5)); }
  vec2 u2 = normalize(d.xz + 1e-5); // sin costura al dar la vuelta
  { float n = tvn(vec3(u2 * 2.6 + T * .012, d.y * 15.)) * .65 + tvn(vec3(u2 * 7. - T * .01, d.y * 34. + 6.)) * .35; k = mix(k, mix(vec3(1.25), hx(0xFFB0A0) * 1.3, D(3)), .80 * ss(.54, .70, n) * ss(.10, .20, d.y) * ss(.62, .34, d.y) * (1. - nz) * (1. - D(8))); }
  vec3 l1 = en_6(0xF8D090, 0xFFC070, 0xD88A40, 0xE07080, 0x3A3888, 0x5A489C), l2 = en_6(0xD89A58, 0xD88848, 0xB06828, 0x9A3C78, 0x222266, 0x38307C);
  for (int i = 0; i < 6; i++) { float fi = float(i); k = en_pira(k, d, a, D(14) + .55 + fi * 1.047, .20 + .06 * sin(fi * 2.4), .17 + .055 * sin(fi * 2.4), l1, l2); }
  float h1 = en_duna(a, 1.3, 1.), h2 = en_duna(a, 4.1, 2.) * .72; vec3 du = en_6(0xF4C484, 0xF6B468, 0xD88E46, 0xD8627A, 0x34347E, 0x4C409A);
  if (d.y < h1) k = mix(ho, mix(du, vec3(1.) * du * 1.25, ss(.012, .0, h1 - d.y)), .55 * ss(-.01, .05, d.y) + .30); if (d.y < h2) k = mix(ho, du * .82, .6 * ss(-.01, .04, d.y) + .25);
  if (D(8) > .01) { vec2 v2 = vec2(-u2.y, u2.x) * T; float n = tvn(vec3(u2 * 5. + T * .8, d.y * 9. - T * .15)) * .6 + tvn(vec3(u2 * 13. + T * 1.5, d.y * 22. + T * .3)) * .4; vec3 po = mix(hx(0xC87A38), hx(0xF6BC74), n); k = mix(k, po, D(8) * (.45 + .50 * ss(.75, .0, d.y) * ss(.25, .6, n))); }
  return mix(ho, k, ss(-.004, .035, d.y)) + en_rayo(d); }
