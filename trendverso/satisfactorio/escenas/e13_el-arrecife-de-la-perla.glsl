// EL ARRECIFE: arena con luz de agua, la estrella de mar que crece brazo por brazo, y el mar de mediodía a noche encendida.
// D(0) = segundos desde el acorde final · D(1) atardecer · D(2) noche · D(3) cámara lejos · D(4..8) brazos · D(9) nota alta · D(10) bajo · D(11) avance del video · D(12) desde dónde mira la cámara al final
vec3 en_hora(int a, int b, int c_){ return mix(mix(hx(a), hx(b), D(1)), hx(c_), D(2)); }
vec3 en_luz(vec3 e){ mat_ = 0; return e / 1.75; } // color que se ve casi igual al sol
float en_agua(vec2 p){ vec2 q = p * .95, i = q; float k = 0.; for (int n = 0; n < 3; n++) { float t = T * .55 * (1. - 3.5 / float(n + 2)); i = q + vec2(cos(t - i.x) + sin(t + i.y), sin(t - i.y) + cos(t + i.x)); k += 1. / length(vec2(q.x / (sin(i.x + t) * 90. + 1e-3), q.y / (cos(i.y + t) * 90. + 1e-3)) + 1e-4); } k /= 3.; return k; }
float en_red(vec2 p){ float a = abs(tvn(vec3(p * .55, T * .30)) - .5), b = abs(tvn(vec3(p * .55 + 7., T * .26 + 4.)) - .5); return ss(.085, .0, a) * .7 + ss(.075, .0, b) * .6; } // red de luz que baja de la superficie
float en_rs(float w){ return 12.6 + 3.4 * cos(5. * w) + .47 * cos(10. * w); }
vec3 en_suelo(vec3 p){ vec2 q = p.xz; float r = length(q), w = at(-q.y, q.x); if (w < -.62832) w += 6.28318; mat_ = 6;
  float n = tvn(vec3(q * .35, 3.)), m = tvn(vec3(q * 1.6, 8.)), red = en_red(q), on = sin(q.x * 2.1 + q.y * .9 + 3.2 * n + .8 * m);
  vec3 k = mix(en_hora(0xC09A64, 0xA8706E, 0x24346E), en_hora(0xE2C48C, 0xD89A86, 0x3C5298), .30 + .45 * n + .20 * m) * (1. + .05 * on);
  k += en_hora(0xFFF6D8, 0xFFB890, 0x3A8CE0) * red * mix(.34, .20, D(2)) * ss(60., 20., r);
  // estrella de mar: cada brazo se estira en su etapa
  int b = int(clamp(floor((w + .62832) / 1.256637), 0., 4.)); float cr = b == 0 ? D(4) : b == 1 ? D(5) : b == 2 ? D(6) : b == 3 ? D(7) : D(8), rs = en_rs(w), dr = -17. * sin(5. * w) - 4.7 * sin(10. * w);
  float rr = min(rs, 8.2) + (rs - min(rs, 8.2)) * cr, e = (r - rr) / sqrt(1. + dr * dr / max(r * r, 9.) * cr); float dn = D(2);
  if (e < 2.45) { float wc = w - 1.256637 * float(b); // piel de la estrella
    float nerv = abs(r * sin(wc)), pu = length(fract(vec2(r * .95, wc * 5.0 + .5 * step(1., mod(r * .95, 2.)))) - .5); mat_ = 4;
    vec3 a1 = en_hora(0xF26A34, 0xE85A4A, 0x6A2470), a2 = en_hora(0xFF9A50, 0xFF8A6A, 0x943A8C); k = mix(a1, a2, .25 + .5 * n + .25 * m); k = mix(k, en_hora(0xFFD9A0, 0xFFC8A0, 0x5AE0FF), ss(.26, .20, pu) * ss(3., 4., r));
    if (dn > .02) { float la = ss(.26, .16, pu) * ss(3., 4., r); k = mix(k, en_luz(hx(0x4AE8FF) * (.45 + .6 * ss(.6, 1., sin(r * .9 - T * 3.4)) + .5 * D(10))), la * dn); }
    k *= 1. - .28 * ss(.35, .0, abs(nerv - .6)) * ss(4., 6., r);
    if (abs(e) < 1.92) { // camino de arena clara, con losas de coral
      mat_ = 4; float an = w * 12.6 * 1.45, f = abs(fract(an * .55) - .5); int j = int(floor(an * .55)) + 300; k = mix(en_hora(0xE8A888, 0xD88A90, 0x3C3E94), en_hora(0xF4C8A4, 0xEEAA9C, 0x5058AE), hsh(j, 3)); k *= 1. - .10 * m; if (f > .465) k *= .72;
      if (abs(e) > 1.72) k = mix(en_hora(0xFF6A5A, 0xF04A7A, 0xC02C9C), k, .1);
      if (abs(e) > 1.72 && dn > .02) k = mix(k, en_luz(hx(0xFF4AB8) * (.5 + .5 * D(10) + .5 * ss(.7, 1., fract(an * .05 - T * .35)))), dn); }
    float cz = 4. * cr * (1. - cr); if (cz > .02) k = mix(k, en_luz(mix(hx(0xFFE08A), hx(0xFF7A3A), .5 + .5 * sin(e * 5. + T * 7.))), .75 * cz * ss(-4.5, 1.5, e)); // el brazo que se está estirando brilla en la punta
    if (e > 1.92) k *= .86; k +=en_hora(0xFFF6D8, 0xFFB890, 0x2A6CD0) * red * mix(.22, .10, dn); }
  else { k *= 1. - .30 * ss(1.1, 0., e - 2.45);
    // arena: estrellitas de plancton que laten de noche
    if (dn > .02) { vec2 c2 = q * 1.7, ic = floor(c2); float h = hsh(int(ic.x) + 300, int(ic.y) + 700); if (h > .72) { vec2 o = fract(c2) - .5 - .3 * (vec2(hsh(int(ic.x) + 31, int(ic.y) + 77), hsh(int(ic.x) + 53, int(ic.y) + 99)) * 2. - 1.); k += hx(h > .86 ? 0x4AF0E8 : 0x6A8CFF) * dn * ss(.17, .03, length(o)) * (.5 + .5 * sin(T * 2. + h * 90.)); } } }
  // el centro: la base de la montaña
  if (r < 5.2) { k = mix(k, en_hora(0xB86A80, 0xA85470, 0x4A2A6A), ss(5.2, 4.4, r)); }
  // cada golpe de la canica deja un anillo de luz en el suelo
  float bl = length(q - BOLA.xz), al = exp(-.35 * max(BOLA.y - .5, 0.)); k *= 1. + .22 * exp(-bl * bl * .8) * al; k += hx(0x5AE8FF) * dn * .35 * exp(-bl * bl * .22) * al;
  // la perla enciende el arrecife: una onda de luz que sale del centro
  if (D(0) > 0.) { float en = ss(2., -2., r - 15. * D(0)); if (e < 2.3 && abs(e) > 1.6 && e > -2.) k = mix(k, en_luz(hx(0xFFC850) * 1.1), en); else if (e < 2.) k = mix(k, en_luz(mix(hx(0xF0502A), hx(0xFF8A3A), .5 + .5 * sin(r * 1.1 - T * 2.6))) * (1.35 + .3 * m), .9 * en); float o = r - 15. * D(0); k += mix(hx(0xFFE08A), hx(0x5AF0FF), ss(4., 20., r)) * (.9 * exp(-o * o * .35) * exp(-.35 * D(0)) + .16 * exp(-r * .05) * ss(0., .8, D(0)) * ss(1., -4., o)); }
  return k; }
vec3 en_hor(){ return en_hora(0x46BAD8, 0xDE7E8C, 0x2446A0); }
vec3 piso(vec3 p){ vec3 k = en_suelo(p); float d = length(p.xz - vec2(c[4], c[6])); if (d > 30.) mat_ = 0; float f = ss(16. + 24. * D(3), 50. + 58. * D(3), d); float g = pow(1. - clamp(c[5] / sqrt(d * d + c[5] * c[5]), 0., 1.), 5.); vec2 cm = vec2(c[4], c[6]); if (dot(p.xz - cm, BOLA.xz - cm) < 0.) g = 0.; // lo que queda detrás de la cámara solo se ve reflejado en las canicas
  return mix(k, en_hor() * .56, f) - vec3(.19, .08, .03) * (1. - D(2)) * 4. * g * (1. - g) - mix(vec3(.15, .14, .13), vec3(.34, .32, .24), D(2)) * (g + .5 * pow(g, 7.) + mix(3., .6, D(2)) * pow(g, 12.)); } // a lo lejos el agua se traga la arena
float en_tri(float x){ return abs(fract(x) - .5) * 2.; }
float en_loma(float a, float s, float e){ return .02 + .035 * tvn(vec3(a * 3. * e + s, s, 2.)) + .055 * en_tri(a * 1.113 + s) * en_tri(a * .4777 + .2 + s) + .020 * tvn(vec3(a * 14. * e, s, 7.)) + .012 * abs(sin(a * 40. * e + s * 9.)) * tvn(vec3(a * 8., s, 1.)); }
float en_kelp(float a, float y, float m, float s, float h0){ // bosque de algas a contraluz, hasta la superficie
  float x = (a / 6.2831853 + .5) * m, i = floor(x), f = x - i - .5; int j = int(i) + int(s) * 37 + 600; float h = hsh(j, 5); if (h < .30) return 0.; float H = h0 * (.45 + .55 * h); if (y > H) return 0.;
  float u = y / H, xo = f - (hsh(j, 6) - .5) * .35 - .20 * sin(T * .6 + h * 40. + u * 5.) * u, l = abs(xo) / .30, st = ss(.045, .025, abs(xo)), q = fract(y * 26. + .5 * step(0., xo) + h * 7.);
  float hoja = l < 1. ? ss(.05 + .30 * sqrt(l) * (1. - l) * 1.5, .30 * sqrt(l) * (1. - l) * 1.5 - .04, abs(q - .32 - .30 * l)) : 0.; return max(st, hoja) * ss(H, H * .9, y); }
vec3 cielo(vec3 d){float a = at(d.z, d.x), y = max(d.y, 0.); vec3 ho = en_hor(), me = en_hora(0x2A9ED2, 0x9A5AB0, 0x122A78), ar = en_hora(0x9CECF2, 0xFFB08A, 0x24449C); float dn = D(2);
  vec3 k = mix(ho, me, ss(0., .30, y)); k = mix(k, ar, .55 * ss(.14, .45, y) + .45 * ss(.45, .85, y));
  // rayos de luz que bajan de la superficie
  float s = a * 5.5 + y * 1.6, ra = tvn(vec3(s * 1.9, T * .16, 3.)) * .6 + tvn(vec3(s * 4.7, T * .24, 9.)) * .4; k += en_hora(0xE8FFFA, 0xFFD8A0, 0x5A9CFF) * ss(.50, .82, ra) * ss(.02, .30, y) * mix(.42, .26, dn);
  // superficie del agua, arriba
  if (y > .13) { vec2 q = d.xz / y; float o = en_red(q * 1.3); k += en_hora(0xFFFFFF, 0xFFE0B0, 0x6AB4FF) * o * .42 * ss(.13, .34, y); }
  // plancton
  { vec2 q = vec2(a * 26., d.y * 30. - T * .25), i = floor(q), f = fract(q) - .5; float h = hsh(int(i.x) + 900, int(i.y) + 4000); if (h > .80) { vec2 o = .3 * (vec2(hsh(int(i.x) + 901, int(i.y) + 31), hsh(int(i.x) + 77, int(i.y) + 57)) * 2. - 1.); float l = length(f - o); k += mix(hx(0xE8FFFF), hx(h > .9 ? 0x5AF8E8 : 0x9AB4FF), dn) * ss(.13, .03, l) * (.25 + .55 * dn) * (.6 + .4 * sin(T * 1.8 + h * 200.)); } }
  // lomas de coral: crecen con el video
  float g = .55 + .75 * D(11); float h2 = en_loma(a, 4.1, 1.3) * .75 * g, h3 = en_loma(a, 7.7, 1.7) * .55 * g;
  vec3 al = en_hora(0x1E8AA8, 0x7A3F96, 0x12245E); k = mix(k, mix(ho, al, .45), .8 * en_kelp(a, y, 54., 1., .34)); k = mix(k, mix(ho, al, .85), .85 * en_kelp(a, y, 31., 2., .46));
  if (d.y < h2) k = mix(k, mix(ho, en_hora(0x2A7CB8, 0x8A4AA0, 0x1A2C80), .55), .85);
  if (d.y < h3) { k = mix(ho, en_hora(0x2A86A8, 0xA04A88, 0x2A2A80), .70); vec2 q = vec2(a * 60., d.y * 70.), i = floor(q); float h = hsh(int(i.x) + 500, int(i.y) + 60); if (h > .80) k += (h > .9 ? hx(0xFF5AC0) : hx(0x4AF0FF)) * dn * .75 * ss(.40, .10, length(fract(q) - .5)) * (.6 + .4 * sin(T * 2. + h * 90.)); }
  return mix(ho, k, ss(-.004, .07, d.y)); } // neblina de agua en la base: no hay línea de horizonte
