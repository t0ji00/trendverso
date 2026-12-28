// EL CASTILLO DEL DRAGÓN DORMIDO: el lago, el pueblo, la alfombra real, la cama de monedas y un cielo que pasa por la mañana, la tarde, un eclipse, el atardecer y la noche.
// D(0) segundos desde el acorde final · D(1) tarde · D(2) eclipse · D(3) atardecer · D(4) noche · D(5) luz del final · D(6) hasta qué ángulo llegan las monedas · D(7) cámara lejos · D(8) dónde va la luna (0 = tapa el sol)
// D(9) rumbo del sol y la luna · D(10) su altura · D(12) nota alta · D(13) bajo · D(14) rumbo de la cámara al final · D(15) luces encendidas
vec3 en_6(int a, int b, int c_, int d, int e, int f){ return mix(mix(mix(mix(mix(hx(a), hx(b), D(1)), hx(c_), D(2)), hx(d), D(3)), hx(e), D(4)), hx(f), D(5)); }
vec3 en_hor(){ return en_6(0xFFE9D8, 0xFFDF9A, 0xFF8A5A, 0xFFB070, 0x3C5CB8, 0x8A5AC8); }
vec3 en_tin(){ vec3 a = mix(vec3(1.), vec3(1.08, .98, .84), D(1)); a = mix(a, vec3(.52, .38, .78), D(2)); a = mix(a, vec3(1.0, .72, .74), D(3)); a = mix(a, vec3(.30, .36, .82), D(4)); return mix(a, vec3(.32, .30, .74), D(5)); }
vec3 en_moneda(vec2 q, float s, float o){ vec2 a = q * s + o, i = floor(a), f = fract(a) - .5; float h = hsh(int(i.x) + 700 + int(o * 10.), int(i.y) + 400); f -= .16 * (vec2(h, fract(h * 17.)) - .5); float d = length(f); vec3 k = mix(hx(0xF09A10), hx(0xFFDC50), h) * (.70 + .45 * ss(.40, .28, d)); if (d > .30 && d < .36) k *= .72; return d < .43 ? k : vec3(-1.); }
vec3 en_suelo(vec3 p){ vec2 q = p.xz; float r = length(q), w0 = at(-q.y, q.x), w = w0; if (w0 < -.25 || (w0 < .05 && r < 14.5)) w += 6.2831853; vec3 ti = en_tin(), k; float nz = D(15);
  float n = tvn(vec3(q * .33, 3.)), m = tvn(vec3(q * 1.7, 8.)), g = tvn(vec3(q * .085, 5.));
  float pr = 16.5 * exp(-.0466 * w), e = r - pr, ae = abs(e), u = w * pr, bri = 0.;
  float ri = mix(14.7, 10.5, ss(.0, .45, w0)), dl = max(max(ri - r, (w0 - 1.74) * r), max((-.34 - w0) * r, r - 90.)) + .6 * (n - .5) + .15 * sin(w0 * 34.);
  if (dl < 0.) { mat_ = 2; float o = .5 + .5 * sin(q.y * .7 + .8 * sin(q.x * .5 - T * .3) + T * .2); // el lago
    k = mix(en_6(0x1484C8, 0x1C8CC0, 0x2A1C78, 0x7A4AA8, 0x142C80, 0x2C2C90), en_6(0x46C4E8, 0x58C8D8, 0x6A3CA8, 0xF08CA0, 0x2C58BC, 0x5A50C8), o); k = mix(k, en_6(0x8AE8E4, 0xA0E8D0, 0xB060B0, 0xFFC0A0, 0x4A84E0, 0x8A78E8), ss(-1.5, 0., dl) * .75);
    float b = abs(tvn(vec3(q.x * .5 - T * .25, q.y * 1.1, T * .3)) - .5); k += vec3(.15) * ss(.045, .0, b) * mix(1., .4, nz); k += hx(0xFFB04A) * .22 * nz * ss(.55, .75, tvn(vec3(q.x * 2.2, q.y * .8 + T * .4, 4.)));
    float bl = length(q - BOLA.xz), al = exp(-.5 * max(BOLA.y - 1.6, 0.)), e2 = (bl - fract(T * .8) * 3.) / .14; k += vec3(.24) * exp(-e2 * e2) * ss(3., .6, bl) * al; if (dl > -.14) k = mix(k, vec3(.95), .45); }
  else { mat_ = r < 30. ? 1 : 7; k = mix(hx(0x3F8E30), hx(0x9ACC48), .22 + .5 * n + .32 * m - .25 * g); // prado con flores
    { vec2 a = q * 1.5, i = floor(a), f = fract(a) - .5; float h = hsh(int(i.x) + 50, int(i.y) + 90); f -= .5 * (vec2(fract(h * 31.), fract(h * 57.)) - .5); if (h > .80 && length(f) < .10) { k = h > .94 ? hx(0xFF6A9A) : h > .87 ? hx(0xFFE25A) : vec3(.95); } }
    if (dl < .55 && w0 > -.4 && w0 < 1.9) { mat_ = 4; vec2 a = vec2(w0 * r * 1.2, dl * 2.); k = mix(hx(0xCFC4B2), hx(0xEFE6D4), hsh(int(floor(a.x)) + 60, 8)); if (fract(a.x) < .07) k *= .5; }
    if (r < 10.7 && (w0 > -.9 || r < 7.)) { mat_ = 4; vec2 a = q * 1.25; a.x += .5 * mod(floor(a.y), 2.); vec2 i = floor(a), f = fract(a) - .5; k = mix(hx(0xC4BBAE), hx(0xE8DECB), hsh(int(i.x) + 300, int(i.y) + 200)); if (max(abs(f.x), abs(f.y)) > .45) k *= .55; }
    if (w > 1.70 && w < D(17) && ae < 2.15) { mat_ = 4; vec2 a = vec2(u * 1.05, e * 1.05 + .5); a.x += .5 * mod(floor(a.y), 2.); vec2 i = floor(a), f = fract(a) - .5; float h = hsh(int(i.x) + 200, int(i.y) + 500); k = mix(hx(0xD8BF98), hx(0xF2DFBC), h); if (max(abs(f.x), abs(f.y)) > .45) k = hx(0x6C9A3C) * .8; if (ae > 1.98) k = hx(0xA88A66); } // camino del pueblo
    if (w >= D(17) && w < D(18) && ae < 2.15) { mat_ = 0; float a = u * .72, b = e * .72; float s1 = floor(a + b), s2 = floor(a - b); vec2 f = abs(vec2(fract(a + b), fract(a - b)) - .5); k = mod(s1 + s2, 2.) < .5 ? hx(0xC4162E) : hx(0xFFF0D0); if (max(f.x, f.y) > .455) k = hx(0xF0A820); if (ae > 1.86) k = ae > 2.02 ? hx(0x8A1024) : hx(0xFFC030); k *= .92 + .14 * tvn(vec3(q * 22., 1.)); } // alfombra real
    if (w >= D(18) + (ae > 2.15 ? .22 * (n - .5) + .10 * (m - .5) : 0.) && w < 6.24) { float co = ss(.0, .16, D(6) - w - .10 * n) * ss(3.5 + 1.0 * n, 2.9 + 1.0 * n, ae); if (co > .3) { mat_ = 0; bri = 1.; vec3 a = en_moneda(q, 2.9, 0.), b = en_moneda(q, 2.9, 5.5), c2 = en_moneda(q, 2.2, 2.3); k = a.x >= 0. ? a : b.x >= 0. ? b * .82 : c2.x >= 0. ? c2 * .62 : hx(0x8A4C0C); k += hx(0xFFF0A0) * .55 * ss(.80, .92, tvn(vec3(q * 5., T * 1.3))); } } // la cama de monedas del dragón
    vec3 k0 = k; k *= ti; k += k0 * bri * (.45 * D(2) * (1. - D(4)) + .16 * nz); // las monedas brillan solas en el eclipse
    if (nz > .02) { k = mix(k, vec3(.26, .62, .95) * dot(k, vec3(.45, .45, .1)), .45 * D(4) * (1. - bri)); k += hx(0x2A50A0) * .08 * nz;
      if (r > 17.) { vec2 a = q * .42, i = floor(a), f = fract(a) - .5; float h = hsh(int(i.x) + 640, int(i.y) + 610); f -= .6 * (vec2(fract(h * 31.), fract(h * 57.)) - .5); float d2 = dot(f, f); if (h > .55) k += hx(0xFFB040) * nz * (exp(-d2 * 260.) * 1.8 + .30 * exp(-d2 * 16.)) * (.7 + .3 * sin(T * 2. + h * 60.)); } } // farolitos en el prado
    float c0 = length(q - BOLA.xz); k += hx(0xFFA040) * .22 * max(nz, D(2)) * exp(-c0 * c0 * .10) * exp(-.35 * max(BOLA.y - 1.5, 0.)); }
  if (D(0) > 0.) { float o = r - 17. * D(0); k += hx(0xFFD070) * (.75 * exp(-o * o * .22) * exp(-.45 * D(0))) + hx(0xFF9A30) * .55 * ss(0., 1., D(0)) * exp(-r * .13); }
  return k; }
vec3 piso(vec3 p){ vec3 k = en_suelo(p); vec2 cm = vec2(c[4], c[6]); float d = length(p.xz - cm); bool le = d > 46. + 60. * D(7); float f = ss(30. + 74. * D(7), 96. + 300. * D(7), d), nz = max(D(4), .45 * max(D(3), D(2))), g = pow(1. - clamp(c[5] / sqrt(d * d + c[5] * c[5]), 0., 1.), 5.); if (dot(p.xz - cm, BOLA.xz - cm) < 0.) g = 0.;
  k = mix(k, en_hor() * mix(vec3(.60), vec3(.52, .40, .56), nz), f) - f * mix(vec3(.05), vec3(.30, .29, .22), nz) * (le ? .28 : 1.) * (g + .5 * pow(g, 7.) + .6 * pow(g, 12.));
  k *= 1. - 1.7 * D(7) * (1. - D(7)) * nz * f;
  if (le) { mat_ = 1; k /= .55 + .5 * tvn(p * 13.); }
  return k; }
float en_cerro(float a, float s, float e){ return .035 + .040 * sin(a * 2. * e + s) * sin(a * 3. + s * 2.) + .020 * sin(a * 7. * e + s * 3.); }
vec3 en_dir(float a, float h){ return vec3(cos(a) * cos(h), sin(h), sin(a) * cos(h)); }
vec3 cielo(vec3 d){ float a = at(d.z, d.x), y = max(d.y, 0.), nz = D(4), es = max(nz, D(2) * .75); vec3 ho = en_hor(), me = en_6(0xA8DDF5, 0x9AD4E8, 0x5A2C8C, 0xF0609A, 0x1E2C7C, 0x44309C), ar = en_6(0x3E9BE6, 0x3A8AD8, 0x160E3C, 0x5A3AAE, 0x0A1040, 0x140E4E);
  vec3 k = mix(ho, me, ss(0., .26, y)); k = mix(k, ar, ss(.16, .70, y));
  if (es > .02) { vec2 g = vec2(a * 34., d.y * 44.), i = floor(g); float h = hsh(int(i.x) + 900, int(i.y) + 4000); if (h > .78) { vec2 o = .3 * (vec2(hsh(int(i.x) + 901, int(i.y) + 31), hsh(int(i.x) + 77, int(i.y) + 57)) * 2. - 1.); k += vec3(1., .95, .85) * es * ss(.13, .02, length(fract(g) - .5 - o)) * (.55 + .45 * sin(T * 2. + h * 200.)) * ss(.05, .2, y); }
    float vl = dot(d, normalize(vec3(cos(D(14) + 2.2), .55, sin(D(14) + 2.2)))) + .10 * (tvn(d * 4.) - .5); k += nz * exp(-vl * vl * 34.) * mix(hx(0x7A5AE0), hx(0x4AD0E0), tvn(d * 3. + 4.)) * (.18 + .75 * pow(tvn(d * 9.), 2.)) * ss(.05, .3, y); }
  vec3 so = en_dir(D(9), D(10)), lu = en_dir(D(9) + D(8) * .17, D(10) + D(8) * .07); float s = acos(clamp(dot(d, so), -1., 1.)), l = acos(clamp(dot(d, lu), -1., 1.)), di = 1. - nz;
  s *= mix(1.55, 1.16, D(2) * di); l *= 1.16; // el sol y la luna crecen un poco durante el eclipse
  { float sol = ss(.105, .097, s), tapa = ss(.110, .103, l); // el sol, y la luna que le pasa por delante
    k += di * (1. - .8 * D(2)) * (hx(0xFFF4C0) * 1.2 * sol * (1. - tapa) + hx(0xFFD070) * .45 * exp(-s * 4.5));
    vec3 ej = normalize(cross(so, vec3(0., 1., 0.))), ek = cross(ej, so); float an = at(dot(d, ek), dot(d, ej)), ra = tvn(vec3(cos(an) * 3.2, sin(an) * 3.2, T * .25)) * .7 + tvn(vec3(cos(an) * 9., sin(an) * 9., T * .4)) * .5, x = max(s - .102, 0.);
    float co = D(2) * di * (1. - D(3)); k += co * (vec3(1., .95, .88) * 1.5 * exp(-x * 34.) + hx(0xFFB070) * 1.1 * ra * exp(-x * (9. - 3. * D(13))) + hx(0xFF5A9A) * .30 * exp(-x * 4.));
    k = mix(k, hx(0x120A2C), tapa * max(co, sol * di)); float br = D(8); k += co * ss(.0, .12, abs(br)) * ss(.75, .30, abs(br)) * vec3(1., .96, .85) * 2.6 * exp(-pow(length(vec2(dot(d, ej) - sign(br) * -.098, dot(d, ek))) * 26., 2.)); }
  { k = mix(k, vec3(1., .96, .84) * (.98 - .16 * tvn(d * 9.)), nz * ss(.118, .111, s)); k += hx(0xBFD0FF) * .24 * nz * exp(-max(s - .11, 0.) * 7.); } // luna llena
  if (nz > .3 && D(12) > .02) { float pr = -log(D(12)) / 1.6; vec3 f = en_dir(D(9) - .55 + 1.1 * pr, .66 - .30 * pr), t2 = normalize(en_dir(D(9) - .55 + 1.1 * pr + .01, .66 - .30 * pr - .0027) - f); vec3 v = d - f; float x = dot(v, t2), z = length(v - t2 * x); k += nz * vec3(1., .95, .8) * 1.6 * exp(-z * z * 60000.) * ss(-.26, 0., x) * step(x, 0.) * ss(.75, .4, pr); } // estrella fugaz con la nota alta
  vec2 u2 = normalize(d.xz + 1e-5);
  { float n = tvn(vec3(u2 * 2.6 + T * .012, d.y * 11.)) * .62 + tvn(vec3(u2 * 7. - T * .01, d.y * 26. + 6.)) * .38; vec3 cn = mix(mix(vec3(1.2), hx(0xFFB0A8) * 1.3, D(3)), hx(0x6A3C90), D(2) * (1. - D(3))); k = mix(k, cn, .85 * ss(.50, .68, n) * ss(.08, .18, d.y) * ss(.66, .36, d.y) * (1. - nz) * (1. - .55 * D(2))); }
  float h0 = en_cerro(a, .7, 1.) * 1.7 + .05 * abs(sin(a * 9.)) * abs(sin(a * 4. + 1.)), h1 = en_cerro(a, 1.3, 1.) + .02, h2 = en_cerro(a, 4.1, 2.) * .72 + .008 * abs(sin(a * 90.)) + .005 * abs(sin(a * 57.));
  vec3 mo = en_6(0x8CB4E0, 0xA0B4D8, 0x6A3480, 0xA8509A, 0x2A3A8A, 0x54409C), du = en_6(0x7CC08C, 0x98C070, 0x4C2468, 0x8A3E80, 0x1C2A6A, 0x38307C);
  if (d.y < h0) k = mix(ho, mo * mix(1.25, .95, ss(.0, .05, h0 - d.y)), .62 * ss(-.02, .08, d.y) + .22); if (d.y < h1) k = mix(ho, du * mix(1.25, 1., ss(.0, .02, h1 - d.y)), .62 * ss(-.01, .05, d.y) + .28); if (d.y < h2) k = mix(ho, du * .74, .65 * ss(-.01, .04, d.y) + .25);
  return mix(ho, k, ss(-.004, .030, d.y)); }
