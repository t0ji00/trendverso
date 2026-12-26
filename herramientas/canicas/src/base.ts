// Ayudas que tiene a mano el piso y el cielo de cualquier mundo (mundo.glsl). Se explican en GUIA_MUNDOS.txt
export const BASE = `
#define PI 3.14159265
uniform float c[112]; uniform int uSem;
#define TF c[27]
#define BAJO c[28]
#define NOCHE (c[29] > .5)
#define BOLA vec3(c[30], c[31], c[32])
#define D(i) c[80 + (i)]
float T; int mat_ = 0;
float ss(float a, float b, float x){ x = clamp((x - a) / (b - a), 0., 1.); return x * x * (3. - 2. * x); }
float gl(float d, float k){ return d < 0. ? 0. : exp(-k * d); }
vec3 hx(int h){ return pow(vec3(float((h >> 16) & 255), float((h >> 8) & 255), float(h & 255)) / 255., vec3(2.2)); }
float hsh(int i, int j){ uint x = uint(i) * 374761393u + uint(j) * 668265263u + uint(uSem) * 974711u; x = (x ^ (x >> 13)) * 1274126177u; x ^= x >> 16; return float(x & 0xffffffu) / 16777216.; }
int fi(float x){ return int(floor(x)); }
float at(float y, float x){ return (abs(x) + abs(y)) < 1e-9 ? 0. : atan(y, x); }
float ee(int k){ return c[46 + clamp(k, 0, int(c[26]))]; }
float nace(int k, float dura){ return k <= 0 ? 1. : ss(ee(k) - dura, ee(k), T); }
vec3 degradado(vec3 d){ return mix(vec3(c[59], c[60], c[61]), vec3(c[56], c[57], c[58]), ss(-.05, .60, d.y)); } // los dos colores de la paleta
`;
