# Formato 6 · PERSONAJES Y ESCENARIOS RANDOM (kit plano moderno)
El estilo de los capítulos 7 y 8 de «Camino a Doomsday», aprobado por el autor el 3 dic 2026. Es el estilo
por defecto del pipeline cuando el video se anima con el kit (`ANIMATOR=kit`).

## Qué es
Animación 2D del kit (`animador-remotion/src/kit/`): personajes armables con contorno, poses y caras
expresivas, boca sincronizada con la voz, fondos del kit (cine, ciudad, espacio, noticias, gamer, alerta,
escenario, formas…), tarjetas grandes con la palabra clave, cámara y transiciones en cada toma.

## Reglas
- **Sin presentador ni elenco fijo**: en cada video se inventan 3-6 personajes distintos (edad, piel, pelo,
  ropa y colores diferentes) que actúan la frase: fans, críticos, testigos, expertos, público.
  Nunca se parecen a personas reales ni a personajes con derechos (Marvel, etc.).
- **Escenarios random**: muchos fondos distintos; cambia en casi cada toma y nunca repite el mismo dos veces
  seguidas. El estudio de Trendverso («set») no se usa.
- **Tomas llenas**: 2-3 personajes reaccionando + tarjeta corta + objeto. Nada de un personaje solo sobre fondo
  liso más de una vez seguida.
- **Arranque sin intro**: voz y acción desde el segundo 0. El gancho no es "Capítulo X de la serie…".
- **Duración**: 60-75 s (marca «[60-75 s]» en el tema) o lo que pida el formato; ~2,35 palabras por segundo.
- **Ritmo**: toma nueva cada 2-3,5 s; pausas dentro de una escena de 0,7 s como máximo.
- **Subtítulos** con la ortografía del guion (nunca la escritura fonética de la voz).
- **Datos**: solo verificados; cifras copiadas de la fuente (nada de redondear de memoria); superlativos
  comprobados; el gancho y la miniatura tienen que ser verdad literal, sin dobles lecturas.
- **Voz**: narrador de ElevenLabs según el tono (para la serie Doomsday fue Brian).
- **Humor**: 1-2 chistes cortos y pícaros; lo que se pasa se corta con "…". Serio con los datos.
- **Miniaturas**: dos por video (vertical 1080x1920 y YouTube 1280x720), automáticas: fondo de rayos de color,
  texto de 2-6 palabras con la clave en amarillo, emoji, etiqueta de serie y 2 personajes del reparto.
- **Para videos con publicidad**: nada que caduque ("quedan X días"), cierre con invitación a seguir la página.

## Cómo se produce
`Hacer video corto.command` (todo el pipeline) · `Retomar video.command` (desde el guion si falló) ·
`Rehacer video.command` (re-render con el mismo plan tras corregir subtítulos o tarjetas).

## Archivos
- `prueba.mp4`: el capítulo 8 de Camino a Doomsday (versión para publicidad).
- `miniatura_ejemplo.png`: su miniatura vertical.
- `codigo/LEEME.md`: dónde vive el código.
