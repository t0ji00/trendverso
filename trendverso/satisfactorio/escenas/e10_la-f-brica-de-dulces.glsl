// LA FÁBRICA DE DULCES: visto desde arriba el piso es una paleta gigante. El palito es la entrada y la espiral se pinta sola delante de la canica, hasta el pastel del centro.
// D(0) = ángulo de la espiral ya pintado · D(1) = hasta dónde llega el palito · D(2) = segundos desde el acorde final
vec3 en_choco(vec3 p, float f){ float n = tvn(vec3(p.x * .7 + f, T * .25, p.z * .7)), w = sin(p.x * 1.5 + 2.6 * n + T * .8) * sin(p.z * 1.7 - 2.2 * n - T * .6);
  vec3 k = mix(hx(0x4A2416), hx(0x7A4024), .5 + .5 * w); k = mix(k, hx(0xB9784C), .55 * ss(.62, .95, w));
  float r = length(p.xz - BOLA.xz), e = (r - fract(T * 1.167) * 2.8) / .14; return k + vec3(.22, .13, .08) * exp(-e * e) * ss(2.8, .5, r); }
vec3 en_banda(float t){ vec3 k = mix(hx(0xFF7FA8), hx(0xFF9E8E), ss(.2, 1.1, t)); k = mix(k, hx(0xB08CF0), ss(1.9, 2.4, t)); k = mix(k, hx(0x6FC3F4), ss(3.4, 4., t)); k = mix(k, hx(0x74DDB4), ss(5.6, 6.2, t)); return mix(k, hx(0xFF8DB4), ss(7.9, 8.6, t)); }
vec3 en_campo(vec3 p, float r){ mat_ = 7; vec3 k = mix(hx(0x8EDDC0), hx(0xB4ECCB), tvn(vec3(p.x * .22, 3., p.z * .22)));
  vec2 g = floor(p.xz * 1.6), f = fract(p.xz * 1.6) - .5; float h = hsh(int(g.x) + 500, int(g.y) + 900);
  if (r < 40. && h < .13) { float w = h * 90., x = f.x * cos(w) + f.y * sin(w), z = f.y * cos(w) - f.x * sin(w); if (abs(x) < .26 && abs(z) < .075) { mat_ = 0; float q = fract(h * 77.); k = q < .3 ? hx(0xFF5C93) : q < .55 ? hx(0xFFFFFF) : q < .8 ? hx(0x6C7BF0) : hx(0xFFB64D); } }
  float c = abs(r - 22.6); if (c < 1.05) { mat_ = 4; k = mix(hx(0xE2A868), hx(0xF1C48A), tvn(vec3(p.x, 1., p.z))); if (c > .93) k = hx(0xFFF6E8); }
  return mix(k, hx(0xFFD3DC), ss(34., 80., r)); }
vec3 piso(vec3 p){ float r = length(p.xz), a = at(p.z, p.x); if (a < 0.) a += 6.28318;
  float f = (15. - r) / .857, n = floor((f - a) / 6.28318 + .5), th = a + 6.28318 * n, d = (15. - r) - .857 * th, tr = th < 0. ? th + 6.28318 : th;
  vec3 k = en_campo(p, r);
  float palo = abs(p.z);
  if (p.x > 14. && p.x < 41. && palo < 2.55 && r > 17.3) { float on = ss(D(1) - .8, D(1) + .4, p.x); mat_ = 0; float s = fract((p.x + p.z * .9) / 2.6); vec3 q = mix(hx(0xFFF7F0), hx(0xFFC2D2), ss(.46, .5, s) * ss(1., .96, s)); if (palo > 2.3) q = hx(0xFF6E9C); return mix(hx(0xFFF1EC), q, on); }
  if (r < 17.4) { float on = max(ss(D(0) + .02, D(0) - .22, tr), ss(0., .6, D(2) + .02)); mat_ = 0;
    float b = abs(d), s = .5 + .5 * sin(th * 13. + d * 1.6); vec3 band = en_banda(max(th, 0.)); band = mix(band, vec3(1.), .16 * ss(.45, .55, s));
    vec3 q = b < 1.95 ? band : hx(0xFFF6EE); if (abs(b - 1.95) < .07) q = mix(q, hx(0xE8437A), .55);
    if (r > 17.05) q = hx(0xFF6E9C);
    k = mix(mix(hx(0xFFF1EC), hx(0xFFE4EA), ss(.45, .55, s)), q, on);
    if (th > .8 && th < 2.5) { vec2 e = vec2(max(b - 1.7, 0.), max((abs(th - 1.6) - .40) * r, 0.)); float l = length(e) - .85 * nace(2, 2.8); if (nace(2, 2.8) > .01) { if (l < 0.) { mat_ = 2; return en_choco(p, 0.); } if (l < .2) k = hx(0xFFF9F2); } }
    float m = abs(r - 5.75); if (m < .62) { mat_ = 2; return en_choco(p, 7.); } if (m < .78) k = hx(0xFFF9F2); }
  float g = length(p.xz - BOLA.xz); k *= mix(1., .56, ss(.22, .90, dot(k, vec3(.3, .59, .11)))); return k + k * vec3(1., .72, .30) * .35 * exp(-g * g * 1.1) * exp(-.5 * max(BOLA.y - .5, 0.)); }
vec3 cielo(vec3 d){ float a = at(d.z, d.x), y = d.y; vec3 k = mix(hx(0xFFE0D6), hx(0xFFC1D6), ss(.0, .16, y)); k = mix(k, hx(0xC3B4F5), ss(.12, .42, y)); k = mix(k, hx(0x86B8F6), ss(.38, .85, y));
  float r = length(vec2(atan(sin(a - 3.3), cos(a - 3.3)), y + .10)), q = (r - .52) / .09; if (q > 0. && q < 1.) { vec3 c = q < .2 ? hx(0xA98BF0) : q < .4 ? hx(0x7CC4F6) : q < .6 ? hx(0x8FE6B4) : q < .8 ? hx(0xFFE28A) : hx(0xFF8FA8); k = mix(k, c, .50 * ss(0., .12, q) * ss(1., .88, q) * ss(.02, .12, y)); }
  float n = tvn(vec3(a * 2.6 + T * .012, y * 8., 1.)) * .62 + tvn(vec3(a * 7. + T * .02, y * 21., 5.)) * .38; float nu = ss(.50, .66, n) * ss(.07, .16, y) * ss(.70, .35, y);
  k = mix(k, mix(hx(0xFFA9CB), hx(0xFFF4F6), ss(.5, .74, n)), .9 * nu);
  for (int i = 0; i < 2; i++) { float fi = float(i), x = a * (3.5 + 2. * fi) + fi * 1.3, c = fract(x) - .5, id = mod(floor(x), 7. + 4. * fi), h = (.075 - .025 * fi + .035 * fract(id * .37 + .2)) * sqrt(max(1. - 3.2 * c * c, 0.));
    if (y < h) { vec3 s = fract(id * .41) < .34 ? hx(0xFFB3CB) : fract(id * .41) < .67 ? hx(0xBFE8DC) : hx(0xD9C6F7); float g = h * (.55 + .13 * sin(c * 26. + id * 2.)); if (y > g) s = mix(s, hx(0xFFFDF8), .85); k = mix(s, hx(0xFFD3DC), .38 - .12 * fi); } }
  k *= mix(1., .80, ss(.35, .95, dot(k, vec3(.3, .59, .11)))); /* las colinas nacen de la misma bruma en que se pierde el piso: sin raya en el horizonte */ vec3 br = mix(vec3(c[56], c[57], c[58]), vec3(c[59], c[60], c[61]), .22); return mix(br, k, ss(-.005, .055, y)); }
