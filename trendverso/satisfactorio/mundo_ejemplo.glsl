// EJEMPLO: el mar y el cielo del puerto de juguete (escena_nueva.h). Se escribe directo para Three.js.
vec3 piso(vec3 p){ mat_ = 2; // agua, con anillos que salen de donde va la canica
  vec3 k = mix(hx(0x2F8FB8), hx(0x6CC8DC), .5 + .5 * sin(p.x * 1.1 + .8 * sin(p.z * .9 + T * .3)));
  float r = length(p.xz - BOLA.xz), e = (r - fract(T * .8) * 3.) / .16; k += vec3(.25) * exp(-e * e) * ss(3., .6, r);
  return mix(k, vec3(1.), .30 * ss(.93, .99, abs(sin(p.x * 2.3 + sin(p.z * 3.1 + T)) * sin(p.z * 2.1)))); }
vec3 cielo(vec3 d){ float a = at(d.z, d.x); vec3 k = degradado(d);
  float n = tvn(vec3(a * 3. + T * .01, d.y * 11., 1.)) * .65 + tvn(vec3(a * 8., d.y * 25., 5.)) * .35; k = mix(k, vec3(1.), .8 * ss(.52, .74, n) * ss(.02, .12, d.y) * ss(.55, .25, d.y));
  float h = .035 + .025 * sin(a * 5.) + .012 * sin(a * 13. + 1.); if (d.y < h) k = mix(hx(0x7FB6C9), k, .35); return k; }
