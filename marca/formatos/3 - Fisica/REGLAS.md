# Formato 3 · FÍSICA + MÚSICA ("¿cuál sale primero?")
Simulación de pelotas que rebotan dentro de un aro que gira con una salida. Cada rebote toca la
siguiente nota de una melodía. Hipnótico: la gente se queda a ver quién gana y comenta su apuesta.


> **Desde el 3 dic 2026 no hay elenco fijo.** En la prueba salen el autor, Vale, el Profe y Turbo, pero en los videos nuevos los personajes se inventan en cada historia.

## Cuándo usarlo
Videos de relleno entre capítulos, días sin tema fuerte, o para enfrentar personajes, equipos o
"Team A vs Team B" de un tema viral (ej.: dos videojuegos, dos estrenos), con lo que se enfrenta en el tema (equipos, países, juegos, opciones de una encuesta viral).

## Estructura (prueba: el autor vs Vale, 22 s)
1. **0-1 s**: pregunta en pantalla "¿CUÁL SALE PRIMERO?" + la voz invita a comentar ANTES de que termine.
2. **Tensión** (15-20 s): rebotes con nota musical, el aro cambia de color con cada nota, contadores de rebotes.
3. **Final**: una pelota se escapa → golpe, confeti, "¡GANA …!" y la reacción del ganador ("¡Te lo dije!").
4. **Cierre**: "¿Acertaste? Comenta 👇". 
La simulación se calcula antes (Python) con una semilla, así se elige quién gana y en qué segundo.

## Título
≤ 40 caracteres, 1 emoji. Ej.: «Perros vs gatos: ¿quién sale? 🔴».

## Voz
Casi sin voz: una frase del narrador al inicio y un remate al final. La música ES el contenido.

## Visual
- Fondo oscuro morado; aro de neón con brillo; estela detrás de cada pelota; onda en cada choque.
- Las pelotas llevan la cara o el ícono de cada bando (personaje inventado, bandera, objeto) y cambian de cara al final.
- Melodías: solo de dominio público (Beethoven "Para Elisa", Mozart, Bach…) o propias. Nada con derechos.

## Sonido
Nota de piano sintetizada por rebote, golpe + brillo al ganar. Sin música de fondo.

## Lista antes de publicar
- [ ] El ganador sale entre los 15 y 21 s (ni muy rápido ni aburrido).
- [ ] La melodía es de dominio público.
- [ ] La pregunta se lee en el primer segundo.

Archivos: `prueba.mp4`, `codigo/fisica_plan.py` (simulación + audio), `codigo/Formatos.tsx` (Fisica).
