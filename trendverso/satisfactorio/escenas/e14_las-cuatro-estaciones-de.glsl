// LAS CUATRO ESTACIONES: el jardín-abanico sobre el lago y el cielo que cambia con cada estación.
// D(0) = segundos desde el acorde final · D(1) verano · D(2) otoño · D(3) invierno · D(4) noche · D(5) amanecer · D(6) hasta dónde se abrió el abanico · D(7) cámara lejos · D(8..12) bordes de los gajos · D(13) bajo · D(14) nota alta · D(15) desde dónde mira la cámara al final
vec3 en_6(int a, int b, int c_, int d, int e, int f){ return mix(mix(mix(mix(mix(hx(a), hx(b), D(1)), hx(c_), D(2)), hx(d), D(3)), hx(e), D(4)), hx(f), D(5)); }
vec3 en_hor(){ return en_6(0xFFD2DC, 0xD4F0CC, 0xFFC088, 0xDCE4F8, 0x5A4AA0, 0xFFBE80); }
float en_nz(){ return D(4) * (1. - D(5)); } // cuánto es de noche
vec3 en_tin(){ vec3 a = mix(vec3(1.), vec3(1., 1.02, .95), D(1)); a = mix(a, vec3(1.05, .88, .76), D(2)); a = mix(a, vec3(.90, .96, 1.06), D(3)); a = mix(a, vec3(.40, .42, .88), D(4)); return mix(a, vec3(1.05, .95, .90), D(5)); }
float en_ri(float w){ return 17. + .75 * sin(w * 4. + .6); }
vec3 en_lago(vec2 q, float claro){ mat_ = 2; float o = .5 + .5 * sin(q.x * .7 + .9 * sin(q.y * .55 + T * .35) + T * .25);
  vec3 k = mix(en_6(0x4FA8B8, 0x2E9E9E, 0x8A6A80, 0x6E8CC0, 0x1E2468, 0x2A7CA8), en_6(0x8CD0D0, 0x62C8B0, 0xE09A78, 0xA6BEE4, 0x343C90, 0x4C9CBC), o); k = mix(k, en_6(0x5CD8D0, 0x4CD0B8, 0xD8A070, 0x9CC4EC, 0x2C4CA8, 0x5AD0CC), claro);
  float b = abs(tvn(vec3(q * .8, T * .35)) - .5); k += vec3(.16) * ss(.05, .0, b) * mix(1., .35, en_nz()) * (1. - .75 * D(7)); return mix(k, k * vec3(.62, .74, .90), .8 * D(7) * (1. - claro)); }
vec3 en_suelo(vec3 p){ vec2 q = p.xz; float r = length(q), w = at(-q.y, q.x); if (w < -.2443) w += 6.2831853; vec3 ti = en_tin(); float fr = D(6), nz = en_nz();
  float n = tvn(vec3(q * .45, 3.)), m = tvn(vec3(q * 1.9, 8.)); int z = w < D(8) ? 0 : w < D(9) ? 1 : w < D(10) ? 2 : w < D(11) ? 3 : w < D(12) ? 4 : 5;
  float dentro = 12.0 + .30 * sin(w * 9.) + .18 * sin(w * 23.), dl = min(r - dentro, 22.35 - r); bool gajo = w < fr && dl > 0.;
  vec3 k;
  if (r < 8.3 + .25 * sin(w * 7.)) { mat_ = 4; float an = fract(w * 5.093), ra = fract(r * .9 + .5 * step(.5, fract(w * 2.5465))); k = mix(hx(0xC8C0CC), hx(0xE6DCE0), n * .6 + m * .4); if (an < .05 || ra < .06) k *= .78; if (r > 7.7) k = mix(k, hx(0x86C06A), .8); k *= ti; if (r > 8.0) k *= .8; }
  else if (gajo && z != 1 && z != 5) { float e = r - en_ri(w);
    vec3 a = z == 0 ? hx(0x9CD070) : z == 2 ? hx(0x5CB03C) : z == 3 ? hx(0xE08A3A) : hx(0xBCD0F4), b = z == 0 ? hx(0xFFB4D0) : z == 2 ? hx(0x94D048) : z == 3 ? hx(0xF4B84C) : hx(0xE6EEFF);
    k = mix(a, b, z == 0 ? ss(.35, .6, n * .7 + m * .3) : n * .6 + m * .4); mat_ = z == 4 ? 6 : 7;
    // pétalos, tréboles, hojas o brillos de nieve en el suelo
    { vec2 g = q * 2.6, ic = floor(g); float h = hsh(int(ic.x) + 300, int(ic.y) + 700); vec2 o = fract(g) - .5 - .32 * (vec2(hsh(int(ic.x) + 31, int(ic.y) + 77), hsh(int(ic.x) + 53, int(ic.y) + 99)) * 2. - 1.); float an = h * 40., x = o.x * cos(an) + o.y * sin(an), y = -o.x * sin(an) + o.y * cos(an);
      float ho = ss(.17, .12, length(vec2(x, y * 1.9))); if (h > .35) { vec3 c2 = z == 0 ? mix(hx(0xFF8CB8), hx(0xFFF0F6), fract(h * 7.)) : z == 2 ? mix(hx(0xF6F07A), hx(0xFFFFFF), fract(h * 7.)) : z == 3 ? (fract(h * 7.) > .5 ? hx(0xD8322A) : hx(0xFFC83A)) : hx(0xBCD8FF); k = mix(k, c2, ho * (z == 2 ? step(.75, h) : z == 4 ? .5 : .9)); } }
    // pliegues del abanico
    { float pl = fract(w * 19.0986) - .5; k *= 1. - .09 * step(0., pl) - .10 * ss(.03, .0, min(abs(pl), .5 - abs(pl))); }
    if (abs(e) < 2.12) { // camino de arena rastrillada: las líneas se abren donde rebota la canica
      mat_ = 0; vec3 s1 = z == 0 ? hx(0xF0C2CC) : z == 2 ? hx(0xDCD690) : z == 3 ? hx(0xF0B878) : hx(0xC6DAF8), s2 = z == 0 ? hx(0xD890A4) : z == 2 ? hx(0xAEB45C) : z == 3 ? hx(0xCC8444) : hx(0x90B0EA);
      float bl = length(q - BOLA.xz), on = e * 21. + 5. * exp(-bl * bl * .16) * sin(bl * 5. - T * 6.), l = .5 + .5 * sin(on); k = mix(s1, s2, .55 * ss(.35, .9, l)); k *= .96 + .08 * m;
      if (abs(e) > 1.92) { mat_ = 4; k = mix(hx(0x9A8C9C), hx(0xC4B8C0), hsh(int(floor(w * 40.)) + 9, 4)); if (z == 4) k = mix(k, vec3(1.), .5); } }
    if (dl < .30) { mat_ = 4; k = z == 4 ? hx(0xE8F0FF) : hx(0xB4A8B0); k *= .9 + .2 * m; }
    k *= ti; if (nz > .02) k += hx(0x3A4AB0) * .10 * nz; }
  else { k = en_lago(q, gajo ? .85 : 0.); if (gajo) { vec2 g = q * .55, ic = floor(g); float h = hsh(int(ic.x) + 90, int(ic.y) + 40); if (z == 5 && h > .5) k += hx(0xFFB04A) * .35 * nz * ss(.3, .0, length(fract(g) - .5)); if (dl < .25) k = mix(k, vec3(.9), .35); }
    if (!gajo && r > 8.) { float dd = r < 12.5 ? 9. : (w < fr ? r - 22.35 : 9.); if (dd > 0.) k = mix(k, vec3(1.) * en_tin(), .30 * ss(.5, .1, dd)); }
    float bl = length(q - BOLA.xz), al = exp(-.5 * max(BOLA.y - 1., 0.)), e2 = (bl - fract(T * .8) * 3.) / .14; k += vec3(.22) * exp(-e2 * e2) * ss(3., .6, bl) * al; }
  // la varilla del abanico
  if (gajo) { float s = min(min(min(abs(w - D(8)), abs(w - D(9))), min(abs(w - D(10)), abs(w - D(11)))), min(abs(w - D(12)), 1.)) * r; if (s < .16 && abs(r - en_ri(w)) > 2.1) { mat_ = 3; k = hx(0xC88A3A) * ti; } k += hx(0xFFD060) * .8 * exp(-(fr - w) * r * 1.3) * step(fr, 6.05); }
  // sol del final: una onda dorada recorre los gajos
  if (D(0) > 0.) { float o = r - 16. * D(0); k += hx(0xFFE08A) * (.55 * exp(-o * o * .30) * exp(-.5 * D(0))); }
  return k; }
vec3 piso(vec3 p){ vec3 k = en_suelo(p); vec2 cm = vec2(c[4], c[6]); float d = length(p.xz - cm); if (d > 42. + 110. * D(7)) mat_ = 0; float f = ss(26. + 104. * D(7), 80. + 420. * D(7), d), nz = en_nz(), g = pow(1. - clamp(c[5] / sqrt(d * d + c[5] * c[5]), 0., 1.), 5.); if (dot(p.xz - cm, BOLA.xz - cm) < 0.) g = 0.;
  if (length(p.xz) < 23.) k *= 1. - .24 * D(7); return mix(k, en_hor() * mix(.60, .52, nz), f) - f * mix(vec3(.05), vec3(.30, .29, .22), nz) * (g + .5 * pow(g, 7.) + .6 * pow(g, 12.)); }
float en_monte(float a, float s, float an, float al){ float x = abs(mod(a - s + 3.14159, 6.28318) - 3.14159) / an; return al * (1.06 * exp(-x * 2.1) - .06) ; }
float en_loma(float a, float s, float e){ return .02 + .040 * tvn(vec3(a * 2.2 * e + s, s, 2.)) + .022 * sin(a * 5. + s) + .012 * tvn(vec3(a * 11. * e, s, 7.)); }
float en_nube(float a, float y, float s, float vel){ float x = a * 1.9 + T * vel + s * 3.1, i = floor(x), f = fract(x) - .5; int j = int(i) + int(s) * 41 + 500; float h = hsh(j, 5); if (h < .35) return 0.; float y0 = .15 + .10 * s + .06 * h, k = 0.; // nube de estampa japonesa: barras redondas apiladas
  for (int b = 0; b < 3; b++) { float fb = float(b), l = .34 - .10 * fb + .05 * hsh(j, b + 7), xo = f - (hsh(j, b + 11) - .5) * .22, yy = (y - y0 - .030 * fb) / .017, dx = max(abs(xo) - l + .03, 0.) / .035; k = max(k, ss(1.05, .85, length(vec2(dx, yy)))); } return k; }
vec3 cielo(vec3 d){ float a = at(d.z, d.x), y = max(d.y, 0.), nz = en_nz(); vec3 ho = en_hor(), me = en_6(0xA8DCF2, 0x7CD8DC, 0xF88E5E, 0xB4C4EE, 0x34348A, 0xFF8E88), ar = en_6(0x68BCEC, 0x34AEDC, 0xC05A86, 0x8498DC, 0x161A52, 0x86B4F4);
  vec3 k = mix(ho, me, ss(0., .28, y)); k = mix(k, ar, ss(.22, .80, y));
  // estrellas y luna grande de noche
  if (nz > .02) { vec2 g = vec2(a * 34., d.y * 44.), i = floor(g); float h = hsh(int(i.x) + 900, int(i.y) + 4000); if (h > .86) { vec2 o = .3 * (vec2(hsh(int(i.x) + 901, int(i.y) + 31), hsh(int(i.x) + 77, int(i.y) + 57)) * 2. - 1.); k += vec3(1., .95, .85) * nz * ss(.12, .02, length(fract(g) - .5 - o)) * (.5 + .5 * sin(T * 2. + h * 200.)) * ss(.05, .2, y); }
    float lu = acos(clamp(dot(d, normalize(vec3(cos(D(15) + 3.0), .42, sin(D(15) + 3.0)))), -1., 1.)); k = mix(k, vec3(1., .96, .82) * (.95 - .10 * tvn(d * 9.)), nz * ss(.150, .143, lu)); k += hx(0xFFD8A0) * .28 * nz * exp(-max(lu - .15, 0.) * 7.); }
  // rayos del amanecer, como un sol naciente
  { float r = .5 + .5 * sin(a * 24. + T * .15); k += hx(0xFFE6B0) * .20 * ss(.45, .55, r) * D(5) * ss(.0, .25, y) * ss(1.1, .4, y); }
  // montes: tres, cada uno con su gorro de nieve
  for (int i = 0; i < 4; i++) { float fi = float(i), h = en_monte(a, .75 + fi * 1.5708, .30 + .05 * sin(fi * 2.), .235 + .05 * sin(fi * 3. + 1.)); if (d.y < h) { float cap = h - .0, ri = d.y - (.135 + .018 * sin(a * 70.) + .012 * sin(a * 131. + 1.)); vec3 mo = mix(ho, en_6(0x7C94CC, 0x4C94AC, 0xA0587C, 0x8C9CD0, 0x2C2C74, 0xB87C9C), .62); mo = mix(mo, mix(vec3(1.), ho, .18 + .3 * nz), ss(-.004, .006, ri)); k = mix(mo, ho, ss(.09, .0, d.y) * .8); } }
  { float n0 = max(en_nube(a, d.y, 0., .010), en_nube(a, d.y, 1., -.007)); n0 = max(n0, en_nube(a, d.y, 2.2, .005)); k = mix(k, en_6(0xFFFFFF, 0xFFFFFF, 0xFFE0B0, 0xFFFFFF, 0x6A62C0, 0xFFF2DC) * mix(1.5, 1., en_nz()), .75 * n0); }
  float h2 = en_loma(a, 4.1, 1.3), h3 = en_loma(a, 7.7, 1.7) * .62; vec3 l1 = en_6(0xF0A8C4, 0x6CBC84, 0xE88848, 0xC4D2F0, 0x34307E, 0xF0A080), l2 = en_6(0xD88CB4, 0x48A468, 0xD0603C, 0xA8BCE4, 0x28266A, 0xD88478);
  if (d.y < h2) k = mix(ho, l1, .65 * ss(-.01, .06, d.y) + .2); if (d.y < h3) k = mix(ho, l2, .75 * ss(-.01, .05, d.y) + .15);
  return mix(ho, k, ss(-.004, .035, d.y)); }
