# Formato 2 · MAPAS ANIMADOS
Geografía, historia y datos contados sobre un mapa real que hace zoom, se colorea y suelta pines.


> **Desde el 3 dic 2026 no hay elenco fijo.** En la prueba salen el autor, Vale, el Profe y Turbo, pero en los videos nuevos los personajes se inventan en cada historia.

## Cuándo usarlo
Lugares que salen en un video viral, fronteras, distancias, "el país más…", rutas, comparaciones de tamaño,
datos de República Dominicana y el Caribe (nuestro público).

## Estructura (prueba: La Española, 35 s)
1. **0-3 s · Gancho**: zoom rápido desde lejos a un lugar + misterio ("una isla donde caben dos países… y uno es el mío").
2. **Ubicar**: ranking o comparación con lo que la gente ya conoce (#1 Cuba, #2 La Española).
3. **Dato en grande**: contador que sube (76.000 km²).
4. **Colorear**: cada parte del mapa se pinta cuando la voz la nombra (RD azul, Haití rojo).
5. **Zoom al detalle**: pin + ícono (Pico Duarte).
6. **Chiste corto** con algo del mapa (vecinos que piden azúcar).
7. **Cierre que pide comentario**: "comenta de dónde eres" + pines cayendo en las ciudades de nuestro público.

## Título
≤ 40 caracteres, 1 emoji de lugar o bandera. Ej.: «Una isla, dos países 🏝️».

## Voz
Narrador carismático (voz de ElevenLabs según el tono). Orgullo dominicano permitido, siempre con datos exactos.

## Visual
- Mapa vectorial real (world-atlas: 50m para el mundo y 10m para las islas). Mar azul oscuro con olitas.
- Países fuera del tema en gris azulado; el tema en amarillo; cada parte nombrada en su color.
- Cámara: zoom suave (logarítmico) entre escenas; en el cierre se aleja hasta ver todo el público.
- Etiquetas con contorno negro, pines que caen con rebote.
- Banderas: solo dibujadas con sus colores básicos, sin escudos.

## Sonido
Whoosh en cada movimiento grande, pop en cada pin, golpe suave en el gancho.

## Lista antes de publicar
- [ ] Coordenadas y cifras verificadas (área, distancias, rankings) con fuente.
- [ ] Nada político ni que ofenda a un país; comparaciones con respeto.
- [ ] Las etiquetas no tapan el lugar del que se habla.

Archivos: `prueba.mp4`, `codigo/Formatos.tsx` (MapaVideo) y `codigo/mapa_pre.mjs` (prepara el mapa).
