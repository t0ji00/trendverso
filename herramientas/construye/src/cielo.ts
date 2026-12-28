// My Marble World: el fondo del mundo. Un mar de nubes con volumen, sol, luna y estrellas; se calcula una vez por cuadro a media resolución.
export const CIELO = `uniform vec3 ojo, fx, fy, fz, uA, uB, uC, uSol, uSolC, uLuna; uniform float uT, uN, uM; uniform vec4 uI[10];
float h3(vec3 p){ p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float n3(vec3 x){ vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f); return mix(mix(mix(h3(i), h3(i + vec3(1,0,0)), f.x), mix(h3(i + vec3(0,1,0)), h3(i + vec3(1,1,0)), f.x), f.y), mix(mix(h3(i + vec3(0,0,1)), h3(i + vec3(1,0,1)), f.x), mix(h3(i + vec3(0,1,1)), h3(i + vec3(1,1,1)), f.x), f.y), f.z); }
float fb(vec3 p){ return n3(p) * .53 + n3(p * 2.13 + 7.) * .27 + n3(p * 4.4 + 3.) * .13 + n3(p * 9.1) * .07; }
const float TOPE = -6., FONDO = -40.;
float gordas(vec3 p){ vec3 q = p * vec3(.052, .075, .052) + vec3(uT * .012, 0., uT * .007); return .62 * n3(q) + .38 * n3(q * 2.1 + 5.); }
float dens(vec3 p){ vec3 q = p * vec3(.052, .075, .052) + vec3(uT * .012, 0., uT * .007); float al = (p.y + 24.) / 18.; return clamp((fb(q) - .40 - .26 * al) * 8., 0., 1.); }
float banco(vec3 d, float k, float y0, float al){ vec3 q = d * vec3(15., 21., 15.) * (1. + k * .5) + vec3(k * 13. + uT * .006, k * 5., uT * .004); float g = n3(q * .45) * .55 + n3(q) * .30 + n3(q * 2.2) * .17 + n3(q * 4.6) * .09 + n3(q * 9.5) * .045; return g - .61 - (d.y - y0) / al; }
void main(){
  vec3 d = normalize(fz + fx * (u.x * 2. - 1.) + fy * (u.y * 2. - 1.)); float y = d.y;
  vec3 cie = mix(uB, uA, smoothstep(-.10, .34, y)); cie = mix(cie, mix(uB, uC, .5), smoothstep(-.02, -.35, y));
  float ds = max(0., dot(d, uSol)); cie += uSolC * (pow(ds, 6.) * .10 + pow(ds, 90.) * .35 + smoothstep(.9993, .9997, ds) * 9. * (1. - uN));
  // estrellas y luna
  vec3 g = d * 95., i = floor(g), f = fract(g) - .5; float s = h3(i); cie += uN * smoothstep(-.02, .10, y) * step(.955, s) * smoothstep(.16, .02, length(f - (vec3(h3(i + 1.), h3(i + 2.), h3(i + 3.)) - .5) * .5)) * (1. + .7 * sin(uT * 3. + s * 900.)) * (s > .985 ? 2.4 : .8);
  float dl = dot(d, uLuna), rl = acos(clamp(dl, -1., 1.)) / uM, disco = smoothstep(1., .975, rl); vec3 q = d * 40.; float cr = fb(q) * .6 + fb(q * 3.) * .4; cie = mix(cie, vec3(1.25, 1.12, .86) * (.62 + .75 * smoothstep(.3, .65, cr)) * (1. - .25 * rl * rl), disco * uN); cie += uN * vec3(.50, .42, .55) * exp(-max(0., rl - 1.) * 1.7) * .5 * (1. - disco);
  // cirros altos
  if (y > .01) { vec2 p = d.xz / (y + .12); float c = fb(vec3(p * 1.4 + uT * .01, 3.)) ; cie = mix(cie, uB * 1.12 + uSolC * .06, smoothstep(.48, .8, c) * .55 * smoothstep(.01, .1, y)); }
  // bancos de nubes altas en el horizonte, de lejos a cerca
  for (int k = 0; k < 3; k++) {
    float K = float(k), y0 = .02 - K * .085, al = .34 + K * .06, b = banco(d, K, y0, al), m = smoothstep(0., .045, b);
    if (m > .002) {
      vec3 l = normalize(uSol + vec3(0., .35, 0.)); l = normalize(l - d * dot(l, d)); float s1 = b - banco(normalize(d + l * .013), K, y0, al), s2 = b - banco(normalize(d + l * .04), K, y0, al), luz = smoothstep(.0, 1., .34 + s1 * 5.5 + s2 * 2.6);
      vec3 som = mix(uC, uA, .6) * (.60 + .08 * K) + uB * .14, cla = uB * .62 + uSolC * (.50 + .40 * pow(ds, 3.)) + vec3(.10) * (1. - uN) + uN * vec3(.06, .05, .10) - uB * .30 * uN; vec3 c = mix(som, cla, luz); c += uSolC * smoothstep(.10, .0, b) * pow(ds, 5.) * .5; c = mix(c, uB, .34 - K * .14); cie = mix(cie, c, m * smoothstep(-.35, -.05, y));
    }
  }
  // mar de nubes
  vec3 col = vec3(0.); float tr = 1.;
  if (y < -.004) {
    float a = max(0., (TOPE - ojo.y) / y), b = min((FONDO - ojo.y) / y, a + 330.), jit = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))), t = a, paso = (b - a) / 60.; t += paso * jit;
    for (int k = 0; k < 60 && tr > .02; k++) {
      vec3 p = ojo + d * t; float r = dens(p);
      if (r > .003) {
        float o = gordas(p + uSol * 3.) * 1.15 - .40 - .26 * (p.y + uSol.y * 3. + 24.) / 18., o2 = gordas(p + uSol * 8.) - .40 - .26 * (p.y + uSol.y * 8. + 24.) / 18.; float luz = exp(-2.6 * (max(0., o) * 3. + max(0., o2) * 2.) - r * .55), al = smoothstep(-34., -11., p.y);
        vec3 c = mix(mix(uC, uA, .6) * .46, mix(uA, uB, .5) * .82, al) + uSolC * luz * (.62 + .7 * pow(ds, 4.));
        for (int j = 0; j < 10; j++) if (uI[j].w > 0.) { vec2 v = p.xz - uI[j].xz; c += vec3(1., .50, .20) * uI[j].w * .42 * exp(-dot(v, v) / 90.) * al; }
        float ni = 1. - exp(-t * t * .000016); c = mix(c, uB, ni * .6); float ab = (1. - exp(-r * paso * 1.1)) * smoothstep(210., 70., t); col += tr * ab * c; tr *= 1. - ab;
      }
      t += paso;
    }
    cie = mix(cie, mix(uC, uB, .35), smoothstep(-.02, -.22, y));
  }
  s_ = vec4(col + tr * cie, 1.);
}`.replaceAll('s_', 's').replace('float s = h3(i)', 'float es = h3(i)').replace('step(.955, s)', 'step(.955, es)').replace('+ s * 900.', '+ es * 900.').replace('(s > .985', '(es > .985');

/** Relieve de cada material (altura en unidades del mundo) y color extra; solo en el mundo de islas. */
export const RELIEVE: Record<string, [string, string]> = {
  piedra: ['.016 * rr(vL * 7.) + .009 * rr(vL * 23.) + .004 * rr(vL * 60.) - .012 * smoothstep(.035, .0, abs(rr(vL * 2.1) + .16 * rr(vL * 13.) - .58))', 'diffuseColor.rgb *= 1. - .22 * smoothstep(.03, .0, abs(rr(vL * 2.1) + .16 * rr(vL * 13.) - .58)) * smoothstep(.45, .6, rr(vL * 1.1 + 4.)); diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(.72, .60, .50), smoothstep(.50, .85, rr(vL * vec3(2.6, .8, 2.6))) * .38); diffuseColor.rgb *= 1. + .22 * (rr(vL * 48.) - .5) - .16 * smoothstep(.55, .0, vM.y);'],
  teja: ['.008 * rr(vL * 8.) + .003 * rr(vL * 30.)', 'diffuseColor.rgb *= .90 + .20 * rr(vL * 26.);'],
  madera: ['.014 * rr(vL * vec3(26., 2.5, 26.)) + .006 * rr(vL * vec3(60., 6., 60.))', 'diffuseColor.rgb *= .80 + .34 * rr(vL * vec3(34., 2.2, 34.));'],
  liso: ['.004 * rr(vL * 26.)', ''],
  tela: ['.004 * sin(vL.x * 160.) * sin(vL.y * 160.)', 'diffuseColor.rgb *= .92 + .14 * rr(vL * 5.);'],
  hoja: ['.03 * rr(vL * 15.)', 'diffuseColor.rgb *= .84 + .36 * rr(vL * 22.);'],
  oro: ['.006 * rr(vL * 18.)', 'diffuseColor.rgb *= .88 + .2 * rr(vL * 9.);'],
  roca: ['.10 * rr(vM * vec3(1.6, 5., 1.6)) + .05 * rr(vM * 7.)', 'float ve = vM.y + .5 * rr(vM * .7); diffuseColor.rgb *= .80 + .34 * smoothstep(.2, .8, fract(ve * 1.15)) ; diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(1.25, 1.02, .82), smoothstep(.45, .6, rr(vec3(3., ve * 1.7, 1.)))); diffuseColor.rgb *= .82 + .32 * rr(vM * 9.);'],
  suelo: ['.0', ''],
  agua: ['.030 * rr(vec3(vM.xz * 4.2 + uT * vec2(.5, .3), uT * .8 + vM.y * 3.)) + .014 * rr(vec3(vM.xz * 10. - uT * vec2(.6, .5), uT * 1.4))', ''],
  foso: ['.030 * rr(vec3(vM.xz * 4.2 + uT * vec2(.5, .3), uT * .8)) + .014 * rr(vec3(vM.xz * 10. - uT * vec2(.6, .5), uT * 1.4))', ''],
};
export const ONDULA = '.030 * sin(dot(vM.xz, vec2(9.5, 5.5)) + 5.5 * rr(vM * .55) + 1.6 * rr(vM * 2.2)) * smoothstep(.25, .6, rr(vM * .45 + 9.)) + .010 * rr(vM * 26.)';
/** Empuja la normal con la pendiente de la altura; se apaga de lejos para que no vibre. */
export const PERTURBA = (h: string) => `#include <normal_fragment_maps>
{ float hB = (${h}) * clamp(1.25 - length(fwidth(vM)) * 14., 0., 1.); vec3 sp = -vViewPosition, sx = dFdx(sp), sy = dFdy(sp), r1 = cross(sy, normal), r2 = cross(normal, sx); float de = dot(sx, r1); vec3 gr = sign(de) * (dFdx(hB) * r1 + dFdy(hB) * r2); normal = normalize(abs(de) * normal - gr); }`;
/** Azulejo: rombos pequeños con junta, alrededor del eje de la pieza. */
export const AZULEJO = `float an = atan(vP.z, vP.x) * 48. / 6.28318, fy = vP.y * 9.; vec2 cz = vec2(floor(an), floor(fy)), fz2 = vec2(fract(an), fract(fy)) - .5; float ro = abs(fz2.x) + abs(fz2.y), jt = max(abs(fz2.x), abs(fz2.y)); float az = hh(vec3(cz, 3.)); diffuseColor.rgb *= .78 + .42 * az; diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.95, .83, .58), smoothstep(.27, .23, ro) * .92); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.42, .30, .20), smoothstep(.45, .49, jt) * .7);`;
