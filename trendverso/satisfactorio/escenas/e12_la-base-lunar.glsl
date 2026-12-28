// LA BASE LUNAR: suelo de polvo lila con cráteres, cielo del espacio con nebulosa, un planeta de anillos y otro azul.
// D(0) = segundos desde el despegue · D(1) invernadero · D(2) paneles · D(3) dirección del planeta grande · D(4) nota alta · D(7) bajo
vec3 en_luz(vec3 e){ mat_ = 0; return e / 1.75; } // color que se ve casi igual al sol
// un cráter por celda: fondo hundido, borde claro; la luz entra del lado del sol
vec3 en_crater(vec2 p, float e, float se, vec2 sol, float si){ vec2 q = p / e, i = floor(q); int a = int(i.x) + 300, b = int(i.y) + 700 + int(si) * 50; float h = hsh(a, b); if (h > .72) return vec3(0.);
  float r = .16 + .20 * hsh(a, b + 1); vec2 o = vec2(.5) + (.5 - r * 1.35) * (vec2(hsh(a, b + 2), hsh(a, b + 3)) * 2. - 1.), w = fract(q) - o; float d = length(w) / r, l = dot(w / (length(w) + 1e-4), sol);
  float f = ss(1., .80, d), ro = exp(-pow((d - 1.05) / .13, 2.)); return vec3(f * (-.20 - .30 * l * ss(.15, .85, d)) + ro * (.22 + .22 * l), f, ro); }
float en_vuelta(vec2 p){ float a = at(-p.y, p.x); if (a < 0.) a += 6.28318; return a; }
float en_senda(vec2 p){ float a = en_vuelta(p), r = length(p), k = a < 2.80 ? mix(11.5, 9.9, a / 2.80) : mix(9.9, 8.7, clamp((a - 2.80) / 1.6, 0., 1.)), d = a < 4.4 ? abs(r - k) : 9.; if (p.y > -.2) d = min(d, p.x > 3. ? abs(p.x - 11.5) + max(p.y - 40., 0.) : 9.); return d; }
vec3 en_suelo(vec3 p){ vec2 q = p.xz, sol = normalize(vec2(c[11], c[13]) + 1e-4); float r = length(q), n = tvn(vec3(q * .22, 3.)), m = tvn(vec3(q * 1.3, 8.)), se = en_senda(q); mat_ = 6;
  vec3 k = mix(hx(0x4A4478), hx(0x8A80B4), .20 + .55 * n + .25 * m);
  vec3 g = en_crater(q + 2., 6.5, 1., sol, 0.), s = en_crater(q, 2.1, 1., sol, 1.), G = en_crater(q + 9., 17., 1., sol, 2.); float li = ss(1.6, 2.4, se) * ss(5.2, 6.2, r); k *= 1. + li * (g.x * 1.5 + s.x * 1.1 * (1. - g.y)) + G.x * ss(18., 24., r); k = mix(k, k * vec3(.70, .80, 1.35), li * max(g.y, .6 * s.y) * .8);
  // huellas de los exploradores en la pista de afuera
  float hu = min(abs(abs(r - 18.8) - .5), 9.); if (hu < .13) k *= .80 + .12 * step(.5, fract(en_vuelta(q) * 60.));
  // pista de aterrizaje junto a la entrada: placas, flechas amarillas, círculos para las naves y borde de luces
  float pi_ = length(vec2(q.x - 15.45, q.y - clamp(q.y, .5, 26.))); if (pi_ < 2.35 && q.x > 13.1) { mat_ = 4; vec2 w = vec2(q.x - 15.3, q.y); k = mix(hx(0x565A86), hx(0x6E72A0), hsh(int(floor(w.y * .5)) + 500, int(floor(w.x * .9)) + 60)); if (abs(fract(w.y * .5) - .5) > .485 || abs(fract(w.x * .9) - .5) > .475) k *= .55;
    float ch = fract((w.y + abs(w.x) * .8) * .8 - T * .25); float z7 = mod(w.y - .2, 7.4) - 3.7, cr = length(vec2(w.x, z7)); if (cr > 1.6 && abs(w.x) < .62 && ch < .30) k = hx(0xF0B428) * .85; if (cr < 1.42) { k = hx(0x3C4070); if (cr > 1.24) k = hx(0xE6E4F2) * .85; else if (cr > .95 && cr < 1.05) k = en_luz(hx(0x3CE0F0) * (.45 + .5 * D(7))); }
    if (pi_ > 2.08) { k = fract((q.y - w.x) * .9) < .5 ? hx(0xE8B020) * .85 : hx(0x2A2C48); } if (pi_ > 2.27) k = hx(0xD8D6E8) * .8; }
  // huerto: tierra con surcos verdes a los dos lados del camino de la segunda etapa
  float va = en_vuelta(q), hj = q.y < -.2 && va < 2.95 ? step(1.62, se) * step(se, 3.7) * ss(0., .15, D(1) * 3.1 - va) : 0.; if (hj > .5) { float su = abs(fract(se * 1.45) - .5), ho = tvn(vec3(q * 5., 1.)); mat_ = 7; k = mix(hx(0x5A3A2C), hx(0x7A5038), ho); if (su < .30) k = mix(hx(0x1E7A34), hx(0x7CC834), ho); if (abs(fract(va * 3.2) - .5) > .47) { mat_ = 4; k = hx(0xA8A8C4); } if (se > 3.52) { mat_ = 4; k = hx(0xD0D0E2) * .85; } }
  // camino de placas: el mismo en todo el suelo, con borde encendido
  if (se < 1.62) { mat_ = 4; float a = abs(q.y) < 40. && q.x > 3. && q.y > -.2 ? q.y : en_vuelta(q) * 10.5, f = abs(fract(a * .62) - .5); k = mix(hx(0x4C4E74), hx(0x626490), hsh(int(floor(a * .62)) + 400, 3)); if (f > .465) k *= .5; if (se > 1.46) { float o = fract(a * .10 - T * .35); k = en_luz(mix(hx(0xE07A1E), hx(0xFFC24A), ss(.7, 1., o)) * (.75 + .35 * D(7) + .4 * ss(.8, 1., o))); } }
  // plataforma de lanzamiento
  if (r < 4.2) { mat_ = 4; k = hx(0x4A4C6C); float a = at(q.y, q.x); if (r > 3.75) k = fract(a * 5.0930 + r * .3) < .5 ? hx(0xE8B020) * .8 : hx(0x24263E); if (r < 3.66 && r > 3.56) k = en_luz(hx(0x58E8FF) * (.6 + .5 * D(7))); for (int i = 0; i < 4; i++) { float w = abs(sin(a + float(i) * .7854)) * r; if (w < .05) k *= .7; } }
  // el despegue ilumina la luna y levanta polvo
  float f = D(0) + .35; if (f > 0.) { k += hx(0xFF8A2A) * (.55 * exp(-r * .16) + .9 * exp(-r * .5)) * ss(0., .6, f); float o = r - 3. - 9. * (1. - exp(-.6 * f)), z = tvn(vec3(q * .8 - normalize(q + 1e-4) * T * 1.4, T * .5)); float w = ss(1.6, -.5, o + 2.6 * (z - .5)) * ss(1.5, 4., r) * exp(-.22 * f); if (w > .25) mat_ = 0; k = mix(k, mix(hx(0xE8A878), hx(0xB4AED0), ss(3., 9., r)) * .66, .75 * w); }
  float b = length(q - BOLA.xz); return k * (1. + .25 * exp(-b * b * .8) * exp(-.5 * max(BOLA.y - .5, 0.))); }
vec3 piso(vec3 p){ vec3 k = en_suelo(p); float d = length(p.xz - vec2(c[4], c[6])); if (d > 60.) mat_ = 0; float f = pow(1. - clamp(c[5] / sqrt(d * d + c[5] * c[5]), 0., 1.), 5.) * .7; return max(mix(k, hx(0x4A3F86) * .56, .95 * ss(18., 150., d)) - vec3(.46, .44, .50) * f * ss(16., 60., d), k * mix(vec3(.45), vec3(.14, .16, .62), ss(20., 60., d))); } // a ras de suelo el piso refleja el fondo claro: se descuenta
float en_tri(float x){ return abs(fract(x) - .5) * 2.; }
float en_sierra(float a, float s){ return .012 + .034 * en_tri(a * 1.11 + s) * en_tri(a * .478 + .2 + s) + .022 * en_tri(a * 2.547 + s * 3.) + .009 * en_tri(a * 6.21 + .3) + .004 * en_tri(a * 15.44); }
// planeta en la dirección C (unitaria): x,y en radios
vec2 en_disco(vec3 d, float az, float el, float r){ vec3 C = vec3(cos(az) * cos(el), sin(el), sin(az) * cos(el)), R = normalize(vec3(-C.z, 0., C.x)), U = cross(R, C); float k = dot(d, C); if (k < .2) return vec2(99.); if (U.y < 0.) U = -U; return vec2(dot(d, R), dot(d, U)) / k / r; }
vec3 en_estrellas(vec3 d, float e, float s){ float a = at(d.z, d.x), y = asin(clamp(d.y, -1., 1.)); vec2 q = vec2(a * e * .9, y * e), i = floor(q), f = fract(q) - .5; float h = hsh(int(i.x) + 900, int(i.y) + int(s)); if (h < .80) return vec3(0.); vec2 o = .32 * (vec2(hsh(int(i.x) + 901, int(i.y) + 31), hsh(int(i.x) + 77, int(i.y) + 57)) * 2. - 1.); float w = length(f - o), t = .7 + .3 * sin(T * 2.2 + h * 300.);
  return mix(hx(0xBFD4FF), hx(0xFFE2C0), fract(h * 77.)) * t * (1.1 * ss(.10, .02, w) * ss(.80, 1., h) + .35 * exp(-w * w * 60.) * step(.95, h)); }
vec3 cielo(vec3 d){ float a = at(d.z, d.x), y = max(d.y, 0.); vec3 k = mix(hx(0x4A2E8C), hx(0x1C1650), ss(0., .28, y)); k = mix(k, hx(0x0C0C34), ss(.22, .75, y));
  // nebulosa rosa y celeste
  vec3 q = d * 2.6 + vec3(3., 1., 7.); float n = tvn(q + .6 * tvn(q * 1.7)) * .6 + tvn(q * 2.3 + 4.) * .28 + tvn(q * 5. + 2.) * .12, m = tvn(d * 2.1 + 11.); float w = ss(.46, .74, n); k += mix(hx(0xC43C9C), hx(0x2C8CE0), ss(.40, .62, m)) * .55 * w; k += hx(0xFFA0C8) * .16 * ss(.66, .82, n);
  k += en_estrellas(d, 34., 100.) + .7 * en_estrellas(d, 70., 400.);
  // planeta grande con anillos: se ve al empezar y en el final
  vec2 z = en_disco(d, D(3) - .03, .215, .112); float r = length(z); vec2 sl = normalize(vec2(-.75, .62)); float ca = cos(.38), sa = sin(.38); vec2 g = vec2(ca * z.x + sa * z.y, -sa * z.x + ca * z.y); float an = length(vec2(g.x, g.y / .26)), ani = ss(1.34, 1.38, an) * ss(2.12, 2.06, an) * (1. - .85 * ss(.03, .01, abs(an - 1.78))); vec3 ac = mix(hx(0xFFD9A0), hx(0xE88AB0), ss(1.4, 2.2, an)) * (.80 + .2 * sin(an * 34.));
  k += hx(0xFF9A6A) * .20 * exp(-max(r - 1., 0.) * 2.2) * step(1., r); if (ani > 0. && g.y > 0.) k = mix(k, ac, .92 * ani);
  if (r < 1.02) { vec3 no = vec3(z, sqrt(max(1. - r * r, 0.))); float b = g.y * 5.2 + .35 * sin(g.x * 4. + T * .12) + .9 * tvn(vec3(g * 2.4 + T * .02, 2.)); vec3 pc_ = mix(hx(0xFF9A4A), hx(0xFFD49A), ss(-.4, .6, sin(b * 1.7))); pc_ = mix(pc_, hx(0xE8507A), .75 * ss(.45, .9, sin(b * .9 + 1.))); float lu = clamp(dot(no, normalize(vec3(sl, .75))), 0., 1.); pc_ = pc_ * (.24 + .95 * ss(-.05, .75, lu)); float so = ss(.16, .05, abs(g.y - .16)) * step(0., g.y); pc_ *= 1. - .35 * so; k = mix(k, pc_ + hx(0xFF7AB0) * .25 * pow(r, 6.), ss(1.02, .985, r)); }
  if (ani > 0. && g.y <= 0.) k = mix(k, ac, .95 * ani);
  // planeta azul, del otro lado del cielo
  z = en_disco(d, D(3) + 2.75, .20, .085); r = length(z); k += hx(0x4AA8FF) * .28 * exp(-max(r - 1., 0.) * 3.) * step(1., r); if (r < 1.02) { vec3 no = vec3(z, sqrt(max(1. - r * r, 0.))); float t = tvn(no * 2.3 + vec3(T * .03, 0., 5.)) + .4 * tvn(no * 5. + 3.); vec3 p2 = mix(hx(0x1478D8), hx(0x3CC46A), ss(.68, .76, t)); p2 = mix(p2, hx(0xF4F8FF), .85 * ss(.80, .95, tvn(no * vec3(2.6, 6., 2.6) + vec3(T * .05, 2., 1.)) + .3 * t)); k = mix(k, p2 * (.25 + .95 * clamp(dot(no, normalize(vec3(sl, .7))), 0., 1.)), ss(1.02, .98, r)); }
  // lunita rosada
  z = en_disco(d, D(3) - 1.55, .22, .045); r = length(z); if (r < 1.02) { float cr = ss(.55, .70, tvn(vec3(z * 3., 4.))); k = mix(k, mix(hx(0xF0B8D8), hx(0xB070A8), cr) * (.35 + .8 * clamp(dot(vec3(z, sqrt(max(1. - r * r, 0.))), normalize(vec3(sl, .7))), 0., 1.)), ss(1.02, .97, r)); }
  // sierra lunar en el horizonte, con su lado iluminado
  float hb = en_sierra(a, .37) * 1.25, h = en_sierra(a, 0.) * .85; k += hx(0x9A5CF0) * .26 * exp(-max(d.y - .03, 0.) * 16.); if (d.y < hb) k = mix(hx(0x4A3C8E), hx(0x6E5AB4), ss(0., hb, d.y));
  if (d.y < h) { float w = a + (h - d.y) * 1.6 * (en_tri(a * 9.) - .5), z = en_sierra(w + .012, 0.) - en_sierra(w - .012, 0.); k = mix(hx(0x453C7A), hx(0x9C8ECC), clamp(.35 - z * 60. + .3 * (tvn(vec3(a * 40., d.y * 120., 2.)) - .5), 0., 1.)); k = mix(hx(0x4A3F86), k, ss(0., .018, d.y)); }
  return mix(hx(0x4A3F86), k, ss(-.012, 0., d.y)); }
