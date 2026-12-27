// LA ISLA DEL VOLCÁN, a pleno día: mar turquesa, anillo de coral con una laguna de colores y un volcán de roca negra que echa humo de verdad (sin cubos).
// D(0) = segundos desde el acorde final · D(1) anillo de coral · D(2) laguna de colores · D(3) playa del volcán · D(4) río de lava · D(5) cristales · D(6) bambú · D(7) bajo · D(8) humo
vec3 en_luz(vec3 e){ mat_ = 0; return e / 1.75; } // color que se ve casi igual al sol
// columna de humo: un plano que siempre mira a la cámara, clavado en el cráter; se dibuja en el cielo y sobre el mar lejano
vec4 en_humo(vec3 o, vec3 r, float mx){ vec3 A = vec3(0., 10.3, -14.5); vec2 n = normalize(A.xz - o.xz); float k = dot(r.xz, n); if (k < .02) return vec4(0.); float t = dot(A.xz - o.xz, n) / k; if (t < 0. || t > mx) return vec4(0.);
  vec3 q = o + r * t; float h = q.y - A.y, H = mix(9., 24., D(8)); if (h < -1. || h > H) return vec4(0.); vec2 s = vec2(-n.y, n.x); float w = (1.3 + .30 * max(h, 0.)) * mix(.62, 1.15, D(8)), la = dot(q.xz - A.xz, s) - dot(vec2(.92, -.38), s) * .034 * max(h, 0.) * max(h, 0.), x = la / w; if (abs(x) > 1.6) return vec4(0.);
  vec3 u = vec3(la * .55, h * .50 - T * .75, T * .10); float a = tvn(u) * .56 + tvn(u * 2.2 + 7.) * .30 + tvn(u * 4.9) * .14; vec3 u2 = u + vec3(-.30 * sign(dot(vec2(c[11], c[13]), s)), .34, 0.) * -1.; float b = tvn(u2) * .56 + tvn(u2 * 2.2 + 7.) * .30 + tvn(u2 * 4.9) * .14;
  float de = ss(.34, .60, (1. - x * x) * .72 + (a - .5) * 1.15) * ss(-1., .1, h) * ss(H, H * .45, h), li = clamp(.46 + (a - b) * 2.3 + .10 * h / H, 0., 1.);
  vec3 co = mix(hx(0x4B4658), hx(0xE6DCD8), li); co = mix(co, hx(0xFF7A22), .85 * ss(2.6, -.4, h - 1.2 * D(7))); return vec4(co, .96 * de); }
vec3 en_lava(vec3 p, vec2 v){ vec2 q = p.xz + v * T; float n = tvn(vec3(q * .55, T * .10)), m = tvn(vec3(q * 1.5 + 3. * n, T * .22)), w = pow(1. - abs(2. * n - 1.), 5.), z = pow(1. - abs(2. * m - 1.), 6.), h = clamp(w + .75 * z + .22 * D(7), 0., 1.);
  vec3 k = mix(hx(0x3A0E0A), hx(0xD8280A), ss(.03, .34, h)); k = mix(k, hx(0xFF6A0E) * 1.2, ss(.30, .66, h)); return en_luz(mix(k, hx(0xFFC43A) * 1.3, ss(.68, 1.0, h))); }
float en_seg(vec2 p, vec2 a, vec2 b){ vec2 q = b - a, w = p - a; return length(w - q * clamp(dot(w, q) / dot(q, q), 0., 1.)); }
float en_camino(vec2 p){ vec2 a = p - vec2(0., 14.5), b = p + vec2(0., 14.5); float w = at(a.y, a.x), u = at(b.y, b.x), d = min(en_seg(p, vec2(-17.5, 25.7), vec2(0., 25.7)), en_seg(p, vec2(5.94, 5.0), vec2(-7.1, -3.13)));
  if (w > -1.0126 && w < 1.5708) d = min(d, abs(length(a) - 11.2)); if (u > 2.129 || u < 1.19) d = min(d, abs(length(b) - 13.4)); return d; }
float en_isla(vec2 p){ float n = (tvn(vec3(p * .30, 2.)) - .5) * 1.9 + (tvn(vec3(p * 1.1, 5.)) - .5) * .6; vec2 a = vec2(5.94, 5.0), b = vec2(-7.1, -3.13), ba = b - a, pa = p - a; float h = clamp(dot(pa, ba) / dot(ba, ba), 0., 1.);
  float d1 = length(p - vec2(0., 14.5)) - mix(11.6, 13.4, D(1)), d2 = length(p + vec2(0., 14.5)) - mix(11.6, 17.3, D(3)), d3 = length(pa - ba * h) - (6.6 * D(2) - 3.); return min(min(d1, d2), d3) + n; }
vec3 en_piso(vec3 p){ vec2 q1 = p.xz - vec2(0., 14.5), q2 = p.xz + vec2(0., 14.5); float d = en_isla(p.xz), r1 = length(q1), r2 = length(q2), a2 = at(q2.y, q2.x), a1 = at(q1.y, q1.x); if (a2 < 0.) a2 += 6.28318; vec3 k;
  if (d > 0.) { mat_ = 2; float n = tvn(vec3(p.xz * .11, T * .04)), m = tvn(vec3(p.xz * .5, 4.)); // mar: turquesa en la orilla, azul hondo afuera, manchas de coral
    k = mix(hx(0x12A79C), hx(0x067A9A), ss(.3, 3.6, d)); k = mix(k, hx(0x04487F), ss(3., 13., d + 5. * (n - .5))); k *= 1. - .35 * ss(.55, .72, m) * ss(7., 1.5, d); k *= .72; if (d > 10. + 3. * n) { mat_ = 0; k = mix(k, hx(0x0660C4) * .85, ss(8., 34., d)) * (1.05 + .16 * tvn(vec3(p.x * .5 + T * .2, p.z * 1.1, T * .3))); }
    float r = length(p.xz - BOLA.xz), q = c[68], e = (r - q * 4.2) / .22; k += hx(0xA8F4F0) * .45 * exp(-e * e) * exp(-q * 1.5) * ss(5., .5, r) * exp(-.35 * max(BOLA.y - 1., 0.));
    float o = .5 + .5 * sin(d * 2.6 - T * 1.5 + 2. * m), f = max(ss(.86, .99, o + .35 * (tvn(vec3(p.xz * 2.3, T * .3)) - .5)) * ss(3.4, .2, d), ss(.30, .05, d)); if (f > .5) mat_ = 0; return mix(k, hx(0xC9DDE2) * .62, .9 * clamp(f, 0., 1.)); }
  float n = tvn(vec3(p.xz * .5, 9.)), lado = step(r2, r1 + 2.), se = en_camino(p.xz);
  // la misma arena volcánica en toda la isla: tostada en el anillo, negra al pie del volcán
  mat_ = 6; k = mix(mix(hx(0x8C5E34), hx(0xB98549), n), mix(hx(0x2E2830), hx(0x453A44), n), ss(-1.5, 2.5, r1 - r2)); if (d > -.45) k *= .55;
  if (d < -.9 - 1.5 * n && se > 1.35 + .7 * n && (lado > .5 || D(1) > n * .8 + .05)) { mat_ = 1; k = mix(hx(0x17601F), hx(0x4C9A20), n); }
  // terrazas minerales de los géiseres: el pasto se vuelve roca de colores poco a poco
  float te = D(2) * (1. - lado) * ss(.75, .30, a1 + .5 * (n - .5)) * ss(-1.6, -1.2, a1); if (te > .5) { float b = fract(r1 * .9 + .8 * n); mat_ = 4; k = mix(hx(0xC26A2A), hx(0xE0B070), ss(.1, .8, b)) * .72; if (b < .07) k *= .5; }
  // calzada de losas bajo la canica: es la misma de principio a fin
  float bo = 1.15 + .35 * (n - .5); if (se < bo && d < -.4) { vec2 q = p.xz * 1.5 + .5 * tvn(vec3(p.xz * 1.3, 6.)), i = floor(q), f = abs(fract(q) - .5); float h = hsh(int(i.x) + 400, int(i.y) + 800); mat_ = 4; k = mix(hx(0x4A4650), hx(0x6E6670), h); if (max(f.x, f.y) > .44) k *= .4; }
  if (lado < .5) { // laguna: azul desde el principio; los anillos de colores nacen con los géiseres
    float w = 1. + .09 * (tvn(vec3(q1 * .7, 3.)) - .5) + .03 * sin(a1 * 17. + 2. * n), R = mix(6.6, 8.5, D(2)), x = r1 * w / R;
    if (x < 1.12) { vec3 z = mix(hx(0x0530A0), hx(0x06A8C8), ss(.10, .60, x)); if (x < mix(1.02, .66, D(2))) { mat_ = 2; k = z * .75; } else if (D(2) > .1) { float m = .5 + .5 * sin(x * 40. - T * 1.5); z = mix(hx(0x0FB86A), hx(0xE6D21E), ss(.68, .78, x)); z = mix(z, hx(0xFF8410), ss(.80, .88, x)); z = mix(z, hx(0xB82A0A), ss(.92, 1.02, x)); k = en_luz(z * (.80 + .16 * m + .25 * D(7))); } else { mat_ = 6; k *= .7; } } }
  else { float aro = abs(r2 - 13.4);
    // río de lava en el flanco izquierdo, entre orillas de roca
    float g = D(4), la = max(aro - 2.6, max(2.02 - a2, a2 - mix(2.02, 4.02, g)) * 12.) + (n - .5) * .8; if (g > .02 && la < 0.) { k = en_lava(p, vec2(.10, .32)); if (la > -.16) k = en_luz(hx(0xFF8A20) * 1.1); } else if (g > .02 && la < .9) { mat_ = 4; k = mix(hx(0x1E1619), hx(0x3A2524), n) + hx(0xFF5010) * .10 * ss(.9, 0., la); }
    // cristales: roca violeta con vetas celestes
    float cr = D(5) * ss(4.02, 4.14, a2) * ss(6.05, 5.93, a2) * ss(3.6, 3.0, aro); if (cr > .3) { float v = pow(1. - abs(2. * tvn(vec3(p.xz * .9, 4.)) - 1.), 14.); mat_ = 4; k = mix(hx(0x2A1C4A), hx(0x4A3078), n); if (v > .3) k = en_luz(mix(k, hx(0x38C8FF) * (.8 + .5 * D(7)), ss(.3, .7, v))); }
    // bambú: acequia de agua por dentro
    float a3 = a2 < 3. ? a2 + 6.28318 : a2, ba = D(6) * step(6.02, a3) * step(a3, 7.35); if (ba > .3 && abs(r2 - 11.1) < .5) { mat_ = 2; k = hx(0x0C88B8) * .7; } else if (ba > .3 && abs(r2 - 11.1) < .68) { mat_ = 4; k = hx(0x6A5C54); } }
  // con el acorde final el camino entero se enciende desde el volcán hacia afuera
  if (D(0) > 0.) { float w = ss(0., 1., D(0) * 30. - r2) * ss(.24, .12, abs(se - 1.75)); if (w > .1) k = en_luz(mix(k * 1.75, hx(0xFFA020) * 1.3, w)); }
  float g = length(p.xz - BOLA.xz); return k * (1. + .22 * exp(-g * g * .9) * exp(-.5 * max(BOLA.y - .5, 0.))); }
vec3 piso(vec3 p){ vec3 k = en_piso(p); if (p.z < -14.) { vec3 o = vec3(c[4], c[5], c[6]), r = p - o; float L = length(r); vec4 h = en_humo(o, r / L, L); if (h.a > .01) { k = mix(k, h.rgb / 2.1, h.a); if (h.a > .4) mat_ = 0; } } return k; }
vec3 cielo(vec3 d){ float a = at(d.z, d.x), y = max(d.y, 0.); vec3 k = mix(hx(0x9AD8EC), hx(0x3A98E0), ss(0., .16, y)); k = mix(k, hx(0x1050B4), ss(.12, .55, y));
  // nubes de buen tiempo: base plana, copa redonda, lado de sombra azulado
  float a4 = a + T * .0018; vec3 q = vec3(cos(a4) * 3.4 + 9., y * 8.5, sin(a4) * 3.4 + 9.), q2 = q + vec3(0., .24, 0.); float n = tvn(q) * .55 + tvn(q * 2.3 + 5.) * .30 + tvn(q * 5.1 + 9.) * .15, n2 = tvn(q2) * .55 + tvn(q2 * 2.3 + 5.) * .30 + tvn(q2 * 5.1 + 9.) * .15;
  float nu = ss(.53, .62, n) * ss(.035, .09, y) * ss(.50, .28, y); k = mix(k, mix(hx(0x9DB9DC), hx(0xF6F4F0), clamp(.45 + (n - n2) * 3.2, 0., 1.)), .92 * nu);
  // islas lejanas
  float h = .012 + .018 * sin(a * 5. + 1.) + .012 * sin(a * 11.) + .003 * sin(a * 41.); if (y < h) k = mix(hx(0x3F7FA8), hx(0x8CC6DC), .35 * ss(h, 0., y)); k = mix(mix(vec3(c[56], c[57], c[58]), vec3(c[59], c[60], c[61]), .45), k, ss(-.010, -.001, d.y));
  vec4 hu = en_humo(vec3(c[4], c[5], c[6]), d, 1e5); return mix(k, hu.rgb, hu.a); }
