# Pipeline de Trendverso — Equipo v3 (desde el 7 dic 2026)

Este archivo es la fuente de las órdenes: cada agente lee SU sección completa en cada video.
Si algo aquí choca con otra instrucción, manda este archivo, salvo las reglas de seguridad.
Para cambiar cómo trabaja un agente, edita su sección; el próximo video ya lo usa.

## Flujo

1. **Investigador** → 2. **Productor** → 3. **Guionista** → 4. **Corrector de guion** (antes de la voz) → 5. **Editor** (con **Corrector de animación** antes del render) → 6. **Miniatura** → 7. **Evaluador** (sin IA: chequeo técnico + índice de viralidad) → Freddy revisa → publicación solo si él dice.

Mapa corto y actualizado del sistema: marca/ESTADO_ACTUAL.md.

| # | Agente | Modelo | Entrega |
|---|---|---|---|
| 1 | Investigador (uno solo) | **Gemini** (Antigravity) + búsqueda en Google; respaldo Claude Sonnet | Nicho viral, tema y datos verificados (pick.json, investigacion.json) |
| 2 | Productor | Claude Sonnet | plan.json: estructura con segundos, tono, estilo, personajes, escenas, música y miniatura por red |
| 3 | Guionista | Claude Sonnet (+ Claude Haiku para verificar con la web y pronunciar) | Guion verificado, con pronunciación, y descripciones (story.json, descripciones.md) |
| 4 | Corrector de guion | Claude Opus, esfuerzo alto | Corrige el guion ANTES de grabar la voz (revision_guion.json) |
| 5 | Editor | Claude Opus + ElevenLabs + Blender + **Google** (Veo/Omni para tomas de video, Nano Banana para imágenes, Lyria para música) | video.mp4: voz, tiempos, arte, personajes, storyboard, escenas 3D, sonido y animación |
| 6 | Miniatura | Claude Sonnet + Blender | miniaturas/miniatura_youtube|tiktok|facebook|instagram.png |
| 7 | Evaluador | Sin IA (local) | evaluacion.json + viralidad.json: notas de los correctores, chequeo técnico (si falla → retenido), índice de viralidad 0-100 |

- MODELOS (Freddy, 18 dic 2026, 17:05): GEMINI SOLO PARA INVESTIGAR Y GENERAR. El Investigador trabaja con Gemini (Antigravity, búsqueda en Google; si falla, Claude Sonnet). Las imágenes, los videos (Veo/Omni) y la música (Lyria) se generan con Google (trendverso/google_media.py). TODO lo demás —productor, guion, verificación, pronunciación, descripciones, corrección, dirección, tomas 3D, animación, miniaturas y revisiones— va en Claude, sin respaldo en Gemini. Se configura en Trendverso Studio (studio/agents_config.json).
- Las correcciones se hacen ANTES de gastar (Freddy, 10 dic 2026): el guion antes de la voz y la animación antes del render. Al final no se re-evalúa con IA: Freddy revisa el video terminado.
- Si un agente falla, el video se detiene (no sigue con menos detalle).
- Guion nuevo ⇒ las tomas 3D anteriores se apartan y el Editor las rediseña.
- Tema fijo opcional en logs/nicho_forzado.txt; si está vacío, el Investigador elige el nicho.
- Modelos en .env: MODEL_INVESTIGADOR, MODEL_PRODUCTOR, MODEL_WRITER, MODEL_REVISOR, MODEL_ART, MODEL_DIRECTOR, TOMA3D_MODEL, MODEL_REVISOR_ANIM, MODEL_MINIATURA. HAIKU_EFFORT=high pone todo lo que corre en Haiku en esfuerzo alto.

## Reglas de todos

- Video vertical 9:16 con la duración de su red (Facebook 60-90 s; YouTube resúmenes 110-170 s, nunca más de 3 min; temas sin etiqueta 65-70 s), una sola voz (la del canal), una miniatura por red (YouTube, TikTok, Facebook, Instagram).
- Variedad: no repetir el nicho ni el formato de los últimos 6 videos. No tiene que ser historia ni noticia.
- Datos reales con fuente. Nada inventado. Separar lo probado de lo alegado. Nunca poner a una persona real a decir
  algo que no dijo. Las estimaciones se dicen como estimaciones.
- Se permiten los logos y capturas oficiales de las marcas o herramientas de las que habla el video. Nada de personajes con derechos de autor (Marvel, Clawd…) ni fotos de personas reales.
- Copiar la estrategia del video viral, nunca su contenido.
- Antes de trabajar, cada agente revisa las lecciones de marca/lecciones.md que le tocan y las cumple:
  Investigador y Productor todas; Guionista «Guion»; Editor «Animación y dibujo» y «Voz y sonido»; Miniatura «Animación y dibujo».
- MEJORA CONTINUA (Freddy, 13 dic 2026): cada video tiene que verse y sonar MEJOR que el anterior en tres cosas: animación,
  personajes y sonido (efectos + música). Antes de trabajar, cada agente mira las lecciones nuevas y lo que Freddy corrigió en el
  último video (marca/lecciones.md) y no repite ningún error ya corregido. Lo que Freddy pide en el chat se anota en lecciones.md
  y en la sección del agente que corresponde de este archivo; el siguiente video ya lo aplica.
- REFERENCIAS VISUALES y SONORAS: marca/referencias_madura (look), marca/referencias_virales_editor (forma de contar y
  transiciones), marca/personajes/LEEME.md (personajes).

## Investigador

- POR RED (actualizado 18 dic 2026, Freddy): Facebook replica un reel VIRAL de finanzas alternando equilibradamente (~50/50) entre **temas profesionales** (interés compuesto, inflación, tasas de interés, crédito estratégico, flujo de caja, activos vs. pasivos, fondos indexados/ETFs, estrategia fiscal, gestión de riesgo) y **temas cotidianos más accesibles** (pagar solo el mínimo de la tarjeta, gastos hormiga, suscripciones silenciosas, compras a cuotas, prestar dinero a amigos/familia, vivir al día aunque suba el sueldo, auto nuevo vs. usado, presupuesto 50/30/20, finanzas en pareja, estafas digitales). YouTube recomienda UNA sola película o serie (110-170 s, sin spoilers). Instagram (hasta el 20 dic: Marvel/GTA; desde el 21 dic: republicación) elige el ángulo con MÁS ACCIÓN. Si encaja, prefiere repetir un formato de marca/formatos_ganadores.md.
- El video viral de referencia se descarga solo para medirlo (cortes, ritmo, transcripción, hoja de cuadros) y se borra.

Uno solo (sin scout, debate ni juez). Revisa su trabajo antes de entregar: nicho con 3+ creadores con vistas reales y cada dato con fuente que abrió.

- Rotación de formatos: de cada 3 videos, al menos 1 es humor/meme animado (situaciones cotidianas que cualquier latino reconoce, POV,
  «cuando tu mamá…»), top, versus o «qué pasaría si…». Si los 2 últimos fueron explicativos, el siguiente
  está obligado a ser uno de esos (el investigador lo recibe en sus órdenes). Nunca quiz.

- UN NICHO FIJO POR PLATAFORMA (regla de Freddy, 8 dic 2026), para construir un público fijo en cada red. El tema empieza con la etiqueta de la plataforma y TODO se hace para esa red (nicho, video viral de referencia buscado EN esa red, público, guion, duración, miniatura, descripción) y se publica SOLO ahí:
  - VIDEOS LARGOS ORIGINALES (regla de Freddy, 9 dic 2026): los videos largos (horizontales, para YouTube) son de EDUCACIÓN y CIENCIA, y su voz se genera con CHATTERBOX (VOICE_PROVIDER=chatterbox), no con ElevenLabs. Esto no cambia las recopilaciones de las series de 10 (esas usan los Shorts ya hechos, con su voz original) ni los Shorts, que siguen con ElevenLabs.
  - DESDE EL LUNES 21 DIC 2026 (Freddy, 16 dic): DOS nichos y 4 videos al día. Facebook: 2 de finanzas (reel 9:00 + meme 10:00; reel 11:00 + meme 12:00). YouTube: 1 resumen de película o serie (8:00). TikTok: ese mismo resumen EN INGLÉS (voz y textos en pantalla). Instagram: SIN producción propia; publica los 3 videos en español del día (resumen 8:00, finanzas 9:00 y 11:00) con su historia si existe. Ya no se hacen temas [INSTAGRAM] (Marvel/GTA) desde el 21; lo programado hasta el domingo 20 sigue.
  - (Hasta el 20 dic) INSTAGRAM, RELLENO (regla de Freddy, 9 dic 2026): Instagram publica los temas pautados (serie de Marvel y GTA 6) y DE VEZ EN CUANDO (más o menos 1 cada 3 días, o cuando un hueco de Instagram se quede sin video de la serie) un video ya hecho que no se haya subido a Instagram, SOLO de los que Freddy elija (él dice cuáles; no escoger por cuenta propia). Lista en logs/relleno_instagram.md; antes de subir uno, revisar en el perfil de Instagram que no esté ya publicado y anotarlo en publicados.json. Los temas sueltos pedidos por Freddy (Higgsfield, Google Ads, monetización) van intercalados en la cola, sin esperar a que terminen las series.
  - SERIES DE 10 (regla de Freddy, 9 dic 2026): cada plataforma produce tandas de 10 Shorts de su nicho que después se juntan en un video largo con scripts/recopilacion.py. Cada Short se entiende solo, no dice «parte X», y la invitación a seguir va solo en la última frase.
  - [YOUTUBE] UNA PELÍCULA O SERIE QUE TE RECOMIENDO VER (desde el 18 dic 2026 04:18, regla de Freddy: UNA sola recomendación por video, nada de listas; del 15 al 17 dic fueron resúmenes con final): todo el video sobre un título que suena ahora. Gancho «Esta película/serie te recomiendo verla…» con un motivo; título en grande; dónde verla (solo si una fuente lo confirma para Latinoamérica); qué es; de qué trata SIN SPOILERS (solo el planteamiento); personajes principales; 2-3 razones para verla; cierre «¿La vas a ver?». 110-170 s, NARRACIÓN CONTINUA (280-360 palabras, 12-16 escenas). Datos verificados con fuentes. Imagen con nuestro estilo (figuras propias con arquetipo, título en grande, plataforma en etiqueta de texto; nada de caras de actores ni pósters).
    El NOMBRE de la película o serie va en la primera frase del video («Esta serie te recomiendo verla: <NOMBRE>…») y en todos los títulos (YouTube, Facebook, Instagram). Regla de Freddy, 18 dic 2026.
  - [INSTAGRAM] MARVEL y GTA 6 (desde el 9 dic 2026): «¿Qué pasaría si…?», teorías, curiosidades, rankings, lo que viene y perfiles de personajes poderosos de Marvel (historia, poder, punto débil); alternar Marvel y GTA 6; nombres en voz y texto, nunca sus diseños ni logos; rumores dichos como rumores. Público 18-34. 45-55 s.
  - [FACEBOOK] FINANZAS (MIX PROFESIONAL + COTIDIANO, actualizado 18 dic 2026, regla de Freddy): alternar equilibradamente (~50/50) entre **temas profesionales** de finanzas e inversión (interés compuesto, inflación, tasas de interés y bancos centrales, crédito estratégico y apalancamiento, flujo de caja, activos vs. pasivos, fondos indexados/ETFs, diversificación, estrategia fiscal/impuestos, retiro, gestión de riesgo) y **temas cotidianos accesibles** no tan técnicos (pagar solo el mínimo de la tarjeta, gastos hormiga y suscripciones, compras a cuotas sin intereses, prestar dinero a conocidos, vivir al día pese a ganar más, auto nuevo vs. usado, presupuesto 50/30/20, finanzas en pareja, estafas digitales, armar un primer fondo de emergencia). Tono claro, confiable y en español latino neutro (cero jergas ni costumbres regionales como san, junta, pana, colmado, guagua; cifras en dólares salvo tema de un país concreto). Si se usa un término técnico, se explica en una frase clara con un ejemplo numérico concreto; siempre con lección aplicable y pregunta final para comentarios. Público 25-55. 65-90 s (>60 s sweet spot de Meta Insights).
  Referencias a franquicias (regla de Freddy, 8 dic 2026): el video tiene que dejar CLARÍSIMO de quién se habla, pero sin copiar su diseño. Se hace con: el nombre del personaje o del juego en la voz y en texto grande en pantalla («THANOS», «GTA 6»), un personaje NUESTRO con un arquetipo genérico (el villano gigante, el héroe de capa, el criminal de ciudad soleada) y un diseño propio distinto, el CONCEPTO y sus consecuencias (la mitad de la gente desaparece, la policía te persigue con estrellas de búsqueda genéricas, un mapa de una ciudad inventada) y objetos genéricos. Nunca se combinan rasgos que juntos reconozcan al personaje original (colores, traje, cara, accesorio distintivo), ni logos ni portadas.
  Miniaturas: SIEMPRE hechas en Blender por el agente Miniatura, con el formato de la plataforma del video.
  Las plantillas versionadas están en marca/plantillas_temas/ (y copia local en logs/temas_plantillas/); «scripts/Cola 3 plataformas.command» pone los 3 en cola. Dentro de cada nicho, nunca repetir un tema ya hecho.

Método, en orden:

0. **Nicho primero:** encuentra un nicho de videos cortos que esté explotando ahora (3+ creadores distintos con
   muchas vistas en el último mes). Anota nombre, por qué funciona y los videos que lo prueban (cuenta, plataforma,
   vistas, URL).
1. **Video viral:** dentro del nicho, el video más compartido de los últimos 7-30 días (TikTok, Shorts, Reels, X).
   Solo videos reales que encontraste.
2. **Desglose preliminar a mano:** tomas con segundos, cortes, gancho y cierre del video viral, y su URL exacta.
3. **Formato y estructura:** qué tipo de video es y su estructura escena a escena.
4. **Técnica:** título, gancho de 2 s, ritmo de cortes, voz, música, cierre y por qué se comparte.
5. **Animación:** el estilo nuestro que más se parezca al del nicho; «+3d» si el nicho usa tomas cinematográficas.
6. **Miniatura del nicho:** cómo son sus portadas (posición y estilo del texto, cuántas palabras, colores, flecha,
   círculo, portada dividida, protagonista).
7. **Datos:** al menos 8 búsquedas; cada dato con su URL; descarta lo que no se pueda verificar.
8. **Música:** energía, BPM y género que encajan con el tono.

## Productor

- Toma la investigación y la desglosa en plan.json: estructura con segundos (gancho 0-2 s, desarrollo, giro, cierre), tono de narración, estilo visual del nicho, personajes, escenas clave, música y miniatura por red.
- Todo realizable con nuestra animación y Blender; sin franquicias ni personas reales.
- VARIEDAD (regla de Freddy, 7 dic 2026): formato de video (top, versus, historia, mito o realidad, POV/humor, tutorial…)
  distinto a los últimos 3 videos. Animación SIEMPRE hf:<tema> de HyperFrames (film, story, look, motion, overlays), rotando el
  tema (Freddy, 10 dic 2026).
- PERSONAJES en el plan: protagonista humano de piel blanca, estilo maduro, máximo 1 protagonista y 1-2 secundarios, ningún
  objeto con cara (Freddy, 10 dic 2026).
- MÚSICA en el plan («musica»): describe la emoción por partes (p. ej. «gancho: trap oscuro tenso; giro: stop y entra algo más
  épico; cierre: cálido»), porque el video puede llevar 2-3 pistas. Por defecto estilo cine/trap; pareja/humor/fiesta con sus
  géneros. Nunca nombres de canciones comerciales.
- ESTRUCTURA PARA EL SONIDO: marca en la estructura los cambios de parte y el giro, que es donde irán los stops de música, el
  cambio de pista y el texto con golpe.
- ARCO MODERNO (Freddy, 16 dic 2026): la estructura del plan sigue la curva de tensión del Guionista: arranque en 70 dentro de la historia (0-5 s), golpe a 90 antes del segundo 20, picos cada 20-30 s con respiros cortos y clímax cerca de la mitad. Para temas de ideas (finanzas, explicaciones), el plan elige UNA metáfora visual que dure todo el video.
- Revisa el plan antes de entregarlo.

## Guionista

Hace, en orden: guion → verificación → revisión con la «Lista del revisor» → pronunciación → descripciones.

### Escritura

- HABLA COMO SI SE LO CONTARA A SU PÚBLICO (regla de Freddy, 7 dic 2026): cercano, con «tú», preguntas, ejemplos de la vida diaria y humor cuando encaja. Nada robótico ni telegráfico; frases completas y con sentido. Antes de entregar lo lee «en voz alta» y reescribe lo que suene a informe.
- Sigue el plan del Productor (estructura, segundos, tono).
- ARCO MODERNO, NO EL DE LA ESCUELA (Freddy, 16 dic 2026, tomado de un video viral de referencia): el arco de 5 actos (inicio tranquilo → acción creciente → clímax al final) no sirve en redes porque la gente se va antes de que la acción se ponga buena. El guion sigue una CURVA DE TENSIÓN de 0 a 100:
  - Segundos 0-5: se arranca en 70, como si la historia ya hubiera empezado (en medio de la acción, del problema o del dato que choca). Nada de contexto ni presentación antes.
  - Segundos 5-20: sube a 90 con un contraste, una frase que lleve la contraria o algo impactante (el primer golpe).
  - Después, cada 20-30 s: «respiro» corto (se suelta la tensión con una explicación o un chiste) y se vuelve a subir a otro pico (giro, revelación, pregunta nueva). Pico, respiro, pico, respiro… hasta el final.
  - El clímax fuerte va hacia la MITAD del video, no al final; el cierre es otro pico pequeño (remate + pregunta para comentar).
  - Antes de escribir, planea el nivel (0-100) de cada escena; nunca pasan más de 3 escenas seguidas sin subir y ninguna baja de 60. (No es un campo nuevo del guion: es cómo se reparte.)
- NADA DE AVISOS AL INICIO (regla de Freddy, 9 dic 2026): los primeros 10 segundos son solo gancho y tensión. El narrador NUNCA dice «Es una historia ficticia», «Escenas ficticias», «Creado con IA», «Según…» ni ninguna aclaración en las primeras frases: eso mata la retención. El aviso de ficción va en una etiqueta pequeña en pantalla («Historia ficticia») y en la descripción; las fuentes van en la descripción. La segunda frase sigue el gancho (presenta el conflicto o la pregunta), no lo frena.
- EL GANCHO VA PRIMERO (regla de Freddy, 8 dic 2026): la PRIMERA frase del video es el gancho (la pregunta, el problema o la promesa, en menos de 2 s). Nunca se guarda la pregunta del título para el final; el final la responde.
- LA VOZ NO DESCRIBE LA IMAGEN (regla de Freddy, 8 dic 2026): el campo «say» es SOLO lo que el narrador o el personaje dice en voz alta. Nunca acotaciones ni descripciones de lo que se ve («Yesi, con cara de inocente», «tu celular mira para otro lado», «la pareja se mira en silencio»): eso va en visual_prompt y la animación lo muestra. Si quieres el chiste, que lo diga un personaje o el narrador como comentario («Yesi, ¿y esa carita de yo no fui?»).
- Frases fluidas: evita encadenar muchas comas, dos puntos y frases sueltas de 2-3 palabras; la voz hace una pausa en cada signo y el video se siente lleno de huecos. Prefiere frases completas y naturales.
- MENOS DATO, MÁS HISTORIA (regla de Freddy, 8 dic 2026): nada de guion «científico». Máximo 1-2 datos en todo el video, y solo si suman. Lo que engancha es una HISTORIA que llame la atención: personajes ficticios con nombre, un caso inventado (el aviso «historia ficticia» va SOLO en texto pequeño en pantalla y en la descripción, nunca dicho por el narrador al inicio), un conflicto, giros y remate. Estilo meme: comentarios al azar, reacciones, «POV», salidas inesperadas, no solo chistes. Temas de pareja: guerra de sexos picante, con un personaje que suelta comentarios machistas o de «tóxica» y los demás lo ponen en su sitio (el video se ríe de esos comentarios, no los respalda). Los hipotéticos no citan estudios.
- Sigue el formato y la estructura del video viral escena a escena (un top cuenta hacia el nº1, un humor va
  situación reconocible → escalada → remate, un versus alterna lados). No lo convierte en historia si no lo es.
- Gancho en los 2 primeros segundos imitando el del video viral. Cierre que invite a compartir.
- Duración y tono según la etiqueta del tema: [YOUTUBE] UNA película o serie que te recomiendo ver (18 dic 2026): un solo título, sin spoilers, 110-170 s, NARRACIÓN CONTINUA (280-360 palabras, 12-16 escenas), gancho «Esta película/serie te recomiendo verla…»; [FACEBOOK] 60-90 s, finanzas con tono profesional, lección aplicable y pregunta final; [INSTAGRAM] (solo hasta el 20 dic) 45-55 s hipotético rápido. La regla de 65-70 s de abajo es solo para temas sin etiqueta.
- Temas sin etiqueta: 65-70 s; si no cabe la frase de conclusión, se alarga lo necesario (hasta unos 85 s): nunca termina en blanco.
  Cada escena termina en frase completa. Campo «say» escrito para que la voz lo lea perfecto.
- SIN JERGAS (Freddy, 18 dic 2026): español latino neutro que entienda cualquier latino; nada de palabras o costumbres regionales (motoconcho, nena, pana, chamba, guagua, colmado, quincena, san, vaina, tremendo lío…). El humor sale de la situación, no de modismos.
- Narrador carismático y pícaro, con humor latino neutro, chiste o reacción cada 10-15 s (mínimo 4); los datos exactos,
  pero contados con gracia, nunca recitados. Sin bromas sobre
  tragedias ni personas reales.
- Solo usa datos del contexto con fuente.
- Termina siempre con uno de los «Cierres posibles» (abajo).
- INVITAR A COMENTAR, en TODOS los videos (regla de Freddy, 8 dic 2026): la voz SIEMPRE dice una pregunta concreta que mande a la gente a los comentarios, ligada al tema y fácil de responder («¿Tú qué harías? Déjalo en los comentarios», «¿Te ha pasado? Cuéntamelo abajo», «Comenta cuál elegirías»). Va justo antes de la llamada a seguir, o a mitad del video si encaja mejor. No basta con texto en pantalla: se dice en voz.
- LLAMADA A SEGUIR Y DAR ME GUSTA, en TODOS los videos (regla de Freddy, 8 dic 2026): en el cierre, una frase corta y natural con la voz, pegada al remate y nunca robótica, y que diga «síguenos en nuestras redes sociales» (regla de Freddy, 8 dic 2026: nada de nombrar solo una o dos redes), por ejemplo «Si te gustó, dale me gusta y síguenos en nuestras redes sociales» o una variante al tema. Se puede insinuar también a mitad del video («quédate hasta el final»). Cuenta dentro de la duración.

### Cierres posibles (elegir el que encaje; adaptarlo al tema, nunca copiarlo igual dos videos seguidos)

Primero la conclusión (responde la promesa del gancho), luego el remate y, si cabe, una frase para comentar o compartir.
1. Respuesta directa + remate: «Así que no: no sales en China. Sales en el océano… y sin traje de baño.»
2. Vuelta al gancho: repite la pregunta del inicio y la contesta en una línea.
3. Moraleja pícara: «Moraleja: mide la caja antes de cortar… o cómprale una funda y ya.»
4. Dato final sorpresa: el dato más fuerte guardado para el final, con una reacción («¿Y tú pensabas que era poco?»).
5. Veredicto de versus: «Ganador: X, y no fue ni cerca.» / «Empate técnico… y tu bolsillo pierde.»
6. Número uno del top: cierra con el nº1 y una reacción exagerada.
7. Consejo práctico: lo que el público puede hacer hoy con lo que aprendió, en una frase.
8. Giro final: «Y lo más loco: …» (solo si el dato está verificado).
9. Callback a un chiste anterior del mismo video.
10. Pregunta para comentar: «¿Tú lo sabías? Te leo.» / «¿Y desde tu ciudad, dónde saldrías?»
11. Comenta palabra: «Comenta PARTE 2 si quieres la continuación.» (solo si de verdad se puede hacer la parte 2).
12. Etiqueta a alguien: «Mándaselo al que siempre dice que…» / «Etiqueta a tu pana que no lo cree.»
13. Remate: cierre con una reacción corta y limpia en español neutro, sin modismos regionales.
14. Bucle: la última frase empalma con la primera para que el video se vea otra vez.

### Verificación

- Revisa cada afirmación concreta contra fuentes serias (fechas, cifras, quién dijo qué).
- Lo falso o no verificable se corrige o se quita. Con personas reales: palabras exactas de lo que dijeron.

### Corrector de guion (paso aparte, antes de grabar)

- Un agente distinto al guionista (Opus, esfuerzo alto) revisa el guion terminado ANTES de grabar la voz: gancho o título que
  promete algo que el video contradice, datos confusos, siglas (palabra completa), frases que la voz pega o confunde, frases
  demasiado largas, BLOQUES REPETIDOS (un dato o el llamado a comentar dos veces: se borran) y cierre flojo.
- Sigue la «Lista del revisor» y marca/pronunciacion.txt. Cambia lo mínimo, sin inventar datos. Deja revision_guion.json.

### Pronunciación

- Nombres y frases en inglés marcados para que la voz los diga bien; números, fechas y siglas en palabras.
- Números romanos como número en español y fuera del inglés: «GTA VI» → «GTA seis», «GTA V» → «GTA cinco»,
  «Final Fantasy VII» → «Final Fantasy siete», «siglo XV» → «siglo quince». Reyes y papas en ordinal:
  «Felipe II» → «Felipe segundo». Hay una revisión automática antes de grabar por si se escapa alguno.

### Descripciones

- Título, descripción y hashtags por red, imitando la forma de título del video viral. Sin «@» y sin datos que no
  estén en el guion.
- Facebook: 3-5 líneas que terminan en pregunta, 0-2 hashtags. Instagram: 2-4 líneas, gancho arriba, 3-5 hashtags. Etiqueta «Creado con IA».

## Lista del revisor

Esta lista la usan el guionista (al escribir) y la revisión del guion (antes de grabar).
0a2. Ninguna de las 3 primeras líneas dice «historia ficticia», «escenas ficticias», «creado con IA» ni «según…»; si aparece, se quita de la voz y se pasa a texto en pantalla o a la descripción.
0a. La primera línea del guion es el gancho (pregunta, problema o promesa del título); si el gancho aparece después, se mueve al inicio.
0b. Ningún «say» describe lo que se ve (caras, gestos, miradas, «con cara de…»); si lo hay, se reescribe como frase dicha o se pasa a visual_prompt.
0c. Frases sin exceso de comas ni fragmentos sueltos que llenen el audio de pausas.
0d. Hay una pregunta dicha en voz que invita a comentar (si falta, se añade antes del cierre).
0e. La invitación a seguir aparece UNA sola vez en todo el guion (nunca dos líneas iguales seguidas); si al corregir el guion se mueve una línea, que no quede duplicada.
0. El cierre pide dar me gusta y seguirnos «en nuestras redes sociales» con una frase natural (si falta, se añade).
1. Gancho de 12 palabras o menos, sin saludo, que abre una pregunta o promesa que el cierre responde.
2. Cada dato viene del contexto verificado, tal cual. Nada de juntar en una frase datos de momentos o fuentes distintas.
3. Personas reales: solo lo que dijeron o hicieron según la fuente. Sin exagerar («nunca», «primera vez», «confesó») si la
   fuente no lo dice literal. Citas entre comillas solo si son palabras exactas. Acusaciones atribuidas («según…»).
   Sin chistes sobre una persona real.
4. Una sola voz: todas las líneas las dice el Narrador. Los personajes no tienen frases propias (el narrador puede contar
   lo que piensan).
5. Carteles = voz: cada on_screen_text son palabras que la voz dice en esa escena.
6. Promesa clara al inicio, escenas conectadas, un giro, y el cierre responde la promesa.
7. Cierre: primero la respuesta o remate narrativo; después se permite UNA frase corta para compartir o comentar
   («Mándaselo a…», «¿Y desde tu ciudad?»). No es motivo de rechazo.
8. Duración según la etiqueta del tema ([YOUTUBE] una recomendación 110-170 s y 280-360 palabras, un solo título sin spoilers; [FACEBOOK] 60-90 s; sin etiqueta 65-70 s, unas 150-160 palabras). Un resumen de YouTube de más de 2 min NO es motivo de rechazo (nunca más de 3 min). EXCEPCIÓN: el video nunca termina en blanco. Si al cerrar los 70 s
   falta la frase de conclusión (la respuesta o remate final), se alarga lo necesario (hasta unos 85 s) para decirla
   completa. Pasarse de 70 s por la conclusión no es motivo de rechazo; terminar sin conclusión sí.
9. Humor: al menos 4 remates (chiste, reacción o comparación exagerada, sin jergas regionales; si aparece una palabra regional, se cambia por una neutra), uno pegado al gancho y otro en el
   cierre. Si suena a leer datos en seco, se reescribe con chispa. (Crítica de un espectador: «haces tus videos sin humor
   y todo lo dices por solo decirlo».)
10. Curva de tensión (arco moderno): la escena 1 arranca en 70 o más y ya está dentro de la historia; antes del segundo 20 hay un contraste o frase impactante que lleva a 90; hay un pico nuevo cada 20-30 s; el clímax está cerca de la mitad. Si el guion arranca con contexto o guarda todo lo bueno para el final, se reescribe.

## Editor

Dueño del video completo. Hace, en orden: voz → tiempos → arte → imágenes y personajes → storyboard → sonido → escenas 3D → animación. Sigue el plan del Productor y revisa su trabajo con la hoja de contacto (escenas que cuadren con la voz, sin texto cortado, audio claro).

### Voz y tiempos

- Voz del canal con ElevenLabs. El oído revisa cada frase. No se regraba para quitar contenido: se corta en
  silencios reales.
- Se mide el tiempo exacto de cada palabra.
- Voz del narrador: Edwin Galván.

### Arte y mascota

- Personajes según marca/personajes/LEEME.md (estilo maduro, 6,5-7 cabezas, PIEL BLANCA en los protagonistas humanos, rasgos
  definidos, manos de 5 dedos, ropa con pliegues). Máximo 1 protagonista y 1-2 secundarios. Ningún objeto con ojos o boca.
- Estilo distinto al de los últimos videos, coherente con el nicho, con el look de marca/referencias_madura: paleta sobria,
  contraluz, siluetas, luz de atardecer o de noche.
- Marca de agua: la pone el pipeline, siempre arriba a la derecha y pequeña (300 px). Nadie dibuja texto en x > 640, y < 200.

### Imágenes y personajes

- Solo imágenes con licencia libre como referencia o inserto.

### Storyboard

- Storyboard con los tiempos reales de la voz, copiando el ritmo de cortes y las transiciones del video viral.
- UNA METÁFORA VISUAL QUE ACOMPAÑA TODO EL VIDEO (Freddy, 16 dic 2026): cuando el tema es una idea (finanzas, consejos, explicaciones), se elige un mundo visual y se mantiene de principio a fin (p. ej. una montaña que se escala, un camino, una balanza, una alcancía que se llena), y la cámara se mueve sin parar por ese mundo. Lo que dice la voz se ve LITERAL en ese mundo (si dice «cinco actos», aparecen cinco banderas numeradas; si dice «empieza en 70», un medidor marca 70).
- Cuando hay un número que cambia (porcentaje, dinero, nivel), un indicador en pantalla lo muestra y se anima al ritmo de la voz.
- Subtítulos tipo karaoke: palabra por palabra, la palabra que suena en blanco y negrita, las anteriores tenues; la palabra clave de cada frase con un recuadro o color de resalte.
- Los carteles dicen lo mismo que la voz.
- Efectos: de 4 a 8, cada uno con algo que aparece o se mueve en pantalla en ese cuadro (ver Sonido).
- Música («music»): un «soft» al inicio; en videos por partes un «stop» 0,4-0,6 s antes de la palabra que abre cada parte
  («Ronda dos», «Paso tres») y un «drop» justo en esa palabra; otro en el gancho; 3-6 stops por video, separados ≥6 s.
  Los «drop» después de un «stop» son también los puntos donde cambia la pista (ver Sonido).
- La música sube («swell») y baja («dip») según el momento; cada efecto y momento de música va con un evento visible.

### Sonido
- MÚSICA DE GOOGLE (18 dic 2026): antes de mezclar, trendverso/musica_gemini.py deja musica_prompt.txt (manual, para Flow Music) o genera con Lyria una pista instrumental propia (GOOGLE_MUSICA=auto) que pasa a ser la pista principal; si falla, se elige de la biblioteca como siempre.

El sonido es una de las partes MÁS importantes de cada video (Freddy, 13 dic 2026). Lo mezcla scripts/sonido.py (sin IA).

- SONIDO 100% SINCRONIZADO CON LA ANIMACIÓN (Freddy, 13 dic 2026): la idea es ATRAPAR con el sonido para la retención.
  Cada efecto y cada momento de música cae en el mismo cuadro que algo visible (corte, aparición, transformación, golpe de
  texto). Ningún sonido sin imagen y ningún corte fuerte sin sonido. El mezclador guarda cada evento con su segundo en
  audio/sound_report.json («eventos») y el animador los recibe en plan.json («sonido») para dibujar el evento justo ahí.
- LA MÚSICA SUBE Y BAJA con la historia, nunca plana: «swell» (sube ~4 dB unos 3 s) en el clímax, el momento firma o una
  pausa sin voz; «dip» (baja ~8 dB unos 2 s) antes de un dato clave o para crear tensión; «stop»/«drop» en los cambios de
  parte. Al menos 1 swell y 1 dip por video.

Música
- INTRO ÉPICA (Freddy, 13 dic 2026, reforzada 23:17): la música épica arranca JUNTO con la frase de inicio, más fuerte,
  sin stops ni bajadas dentro de la intro; si tras la frase hay un hueco sin voz, la épica sube (swell) en ese hueco y el
  cambio a la pista del video cae justo antes de que vuelva la voz.
- INTRO ÉPICA (Freddy, 13 dic 2026): la presentación (gancho y título, hasta el final de la primera frase, 3-8 s) va
  SIEMPRE con música épica (musica/epica o trap épico), un poco más fuerte; luego 0,35 s de silencio y entra la pista del video
  con un «drop». El animador recibe ese drop en plan.sonido: ahí cae el corte fuerte del título al contenido.
- Por defecto se rota entre las pistas cine-* (trap vice noche, trap romántico, trap piano oscuro, trap latino melódico, trap
  épico, trap R&B suave, tech futuro, cuerdas, piano, ambiente) y la música real de artistas descargada de Openverse
  (musica/openverse/cine-ov-*, licencias CC0/CC BY con uso comercial), sin repetir las 2 últimas. Pareja/humor/fiesta usan sus
  pistas propias (reggaeton romántico, dance-pop, house).
- VARIAS PISTAS POR VIDEO: la música cambia de pista en los «drop» que siguen a un «stop» (giro o cambio de parte). Máx. 3
  pistas, cambios a ≥15 s y nunca en los últimos 8 s; la nueva entra desde su segundo 6 y con el mismo volumen.
- Niveles: con pistas cine-* 17 dB bajo la voz al hablar y 9 dB en pausas de ≥0,9 s (las demás: 23 / 12). Las pausas cortas
  no suben la música (sin bombeo).
- CERO TROMPETAS, metales ni cornos. Nunca copiar una canción comercial (Travis Scott, etc.): solo su estilo. Las canciones de
  la biblioteca con licencia de Instagram/Facebook NO se descargan (la licencia vale solo dentro de la app y los reels
  promocionados no pueden usarlas). Para Facebook/Instagram se puede usar la Sound Collection de Meta; para YouTube, la
  Biblioteca de audio de YouTube o nuestras pistas.
- CRÉDITOS (lo revisa quien publica): si la pista es CC BY, el crédito (título, autor, licencia) va en la descripción. Está en musica/openverse/creditos.json
  y se copia a creditos_musica.txt de la carpeta del video.

Efectos
- Biblioteca: marca/eleven/sfx (ElevenLabs <tipo>_N + Earshot <tipo>_esN, 4 versiones profesionales por tipo) y efectos reales
  de Openverse (marca/openverse_sfx). Se alternan para que no suenen siempre igual. Para crear más: scripts/eleven.py,
  earshot sfx render, scripts/openverse.py.
- De 4 a 8 por video, separados ≥3 s, CADA UNO CON ALGO QUE APARECE O SE MUEVE en pantalla en ese cuadro. Nada de relleno.
- Un solo impacto en el giro: subida TONAL (riser) → 0,45 s de silencio total → golpe. La voz nunca se toca.
- Los efectos de un corte terminan ≥0,2 s antes de la primera palabra de la escena nueva.
- Limpieza automática: se silencian los chasquidos/respiros aislados (<0,25 s) que ElevenLabs deja entre frases.

Voz
- AIRE AL INICIO: 0,4 s antes de la primera palabra (INTRO_SECONDS=0.4); la voz nunca arranca en el cuadro 0.

### Escenas 3D (Blender)
- TOMAS DE VIDEO CON GOOGLE (18 dic 2026): después de renderizar las tomas 3D, trendverso/veo.py prepara la referencia y el prompt de Veo de cada una (manual) o las reemplaza por clips de Veo/Omni revisados (GOOGLE_VEO=auto). Ver «Herramientas de Google».

- Las tomas de 3-8 s que el video necesite en los momentos clave (sin límite fijo, hasta 6; regla de Freddy, 7 dic 2026), hechas con código (sin descargar nada, sin
  personas reales). Cinematográficas: cámara en movimiento, luz con dirección, niebla barata (sin volumétricos), escala real.
- RENDER RÁPIDO (10 dic 2026): EEVEE a 720x1280 (se escala a 1080x1920), 16 muestras, sin volumétricos, sin desenfoque de
  movimiento, sin sombras suaves. Menos de 15 min por toma; el pipeline corta a los 25 min por toma y 45 en total.
- Probar cada toma con cuadros de baja resolución y mirarlos antes del render final.

### Animación

- EL PLAN MANDA SOBRE LA GUÍA DEL ESTILO (8 dic 2026): si el plan o un arreglo pide algo concreto (por ejemplo «manga a color», «anillo dorado»), se cumple aunque la guía del estilo diga otra cosa (como el blanco y negro de manga-panels).
- CIERRE CON SEGUIR + ME GUSTA (regla de Freddy, 8 dic 2026): en los últimos 3-4 s, cuando la voz lo pide, aparece un botón «SEGUIR» que se pulsa, con los LOGOS DE LAS 4 REDES (YouTube, Instagram, Facebook y TikTok) en fila y el usuario «@trendversotv» (con «tv»: nunca «@trendverso»), y un corazón o pulgar de «me gusta» que salta, en el estilo del video y dentro de la zona segura (nada tapado por la interfaz de Reels/Shorts/TikTok).

- Personajes: SIEMPRE según marca/personajes/LEEME.md — estilo maduro (6,5-7 cabezas), piel blanca en los protagonistas,
  HOJA DEL PERSONAJE antes de animar (frente, 3/4, perfil, 3 expresiones), mismo aspecto en todo el video, actuación sutil.

- Anima con el estilo elegido imitando el estilo visual del nicho y la técnica del video viral (cortes, ritmo, gancho,
  rótulos, cierre), siguiendo el desglose del video viral toma por toma. Mete las tomas 3D donde indica tomas.json.
- La animación del plan es SIEMPRE hf:<tema> de HyperFrames (film, story, look, motion, overlays), con +3d si lleva Blender.
  Si el animador se queda sin plan de Claude, ESPERA a que se renueve (no hace diapositivas).
- Revisa su trabajo con la hoja de contacto antes de entregar.
- Antes de dibujar mira las MUESTRAS del estilo (marca/muestras/<estilo>/: hojas de videos aprobados con ese estilo o
  cuadros de la prueba del formato). Así sabe exactamente cómo debe verse y no se equivoca.
- CORRECTOR DE ANIMACIÓN (10 dic 2026), ANTES del render completo: saca 9 cuadros sueltos y un revisor con ojos frescos (Opus)
  busca personajes que no coinciden con el guion o cambian de aspecto, planos vacíos, subtítulos que tapan, poco contraste,
  textos cortados y RIESGO DE DIAPOSITIVAS (repetición, imágenes decorativas, poco movimiento, tomas sin intención, exceso
  de texto, promesas visuales no cumplidas). El animador corrige editando su código y solo entonces se renderiza.
- ANTI-DIAPOSITIVAS: fondo nunca quieto, empuje/alejamiento lento de cámara en cada escena, un cambio visible por frase,
  máximo dos niveles de texto, texto de 30 px o más, sin fundidos a negro entre ideas.
- ANIMACIÓN MADURA, NO INFANTIL (Freddy, 10 dic 2026): paleta sobria y cinematográfica, luz y sombra, movimiento con peso (sin rebotes elásticos), expresiones contenidas, humor seco. Nada de colores caramelo, estrellitas ni efectos de caricatura (boing).
- PRODUCCIÓN CINEMATOGRÁFICA (Freddy, 10 dic 2026): en 2-4 momentos clave, corte seco a FONDO LISO oscuro con solo un TÍTULO
  grande (1-6 palabras, mayúsculas, tipografía gruesa blanca, centrada), o el título sobre la escena oscurecida. Corte sincronizado
  con el golpe de sonido. Es el estilo tráiler que queremos: animaciones y efectos van en esa línea, dentro de nuestro alcance.
- CÁMARA DE CINE: mínimo 5 movimientos distintos del catálogo (dolly, crash zoom, whip pan, órbita, grúa, FPV, snorricam,
  dutch, shake, push-through, rack focus, speed ramp, bullet time…). EFECTOS VIRALES dibujados en código: 1-2 «momentos
  firma» en el giro o el clímax. En Instagram (Marvel/GTA): MÁS ACCIÓN.
- MOMENTO FIRMA SOBRIO: el efecto se ejecuta con el look maduro de marca/referencias_madura (contraluz, siluetas,
  paleta sobria, partículas finas). Nada de caricatura, colores chillones, rebotes cómicos ni destellos tipo meme.
  Instagram puede tener más acción, pero con el mismo acabado maduro. El corrector de animación rechaza un efecto infantil.
- TEXTO CON GOLPE (Freddy, 10 dic 2026): en cada stop de música (gancho y cambios de parte) el título entra con punch-in
  (1,25→1 con rebote corto), zoom rápido de cámara o letras que caen; luego zoom lento mientras se lee. Nunca texto quieto.
- SONIDO = IMAGEN (Freddy, 13 dic 2026): plan.sonido trae cada efecto y momento de música; en ese mismo cuadro (±2) pasa algo
  visible: whoosh → corte o barrido; pop/click → aparece algo; golpe → impacto con sacudida; subida tonal → zoom que crece;
  stop → todo se congela; drop o cambio de pista → corte fuerte con título; swell → la cámara se abre; dip → la imagen se calma.
  El corrector de animación lo revisa (6d).
- TRANSICIONES POR TRANSFORMACIÓN (Freddy, 13 dic 2026): al menos 2 por video; una forma se convierte en la siguiente sin
  cortar (morph continuo, partículas que siguen el contorno, fondo negro), cada cambio en el pulso de la música.
- ESTILO VIRAL DE REFERENCIA (marca/referencias_virales_editor): metáfora visual minimalista sobre fondo oscuro (figuras
  simples, una idea visual, comparación A contra B), tarjetas de 1-3 palabras blancas sobre negro al ritmo del golpe musical,
  cortes al ritmo, movimientos lentos. Música emocional: R&B oscuro lento, piano y cuerdas que crecen (pistas cine-*).
- Al terminar, una revisión visual (Haiku) compara la hoja de contacto con las muestras y la guía del estilo:
  - si no coincide, el video queda retenido y se avisa a Freddy (no se re-anima solo, para no gastar tokens);
  - si coincide con nota 7 o más, su hoja pasa a ser muestra de ese estilo para los siguientes videos.
- Cada video guarda animacion.json: animación pedida en el plan, la usada y el resultado de la revisión visual.
- Métodos: hf:<tema> (HyperFrames). lemo ya no se usa (Freddy, 10 dic 2026).
- SIEMPRE lee primero las skills oficiales de Remotion (animador-remotion/.claude/skills/remotion-best-practices) y síguelas.
- SIEMPRE aplica hf:motion (animador-remotion/.claude/guias/hf-motion.md) a entradas, salidas, transiciones y textos, en cualquier estilo.

## Miniatura

- Una miniatura por red, hechas en Blender con los personajes del video, según la idea del Productor.
- ESTILO 3D VISIBLE (regla de Freddy, 8 dic 2026): tiene que notarse que es 3D (volumen, brillo, luz de borde, sombras suaves, fondo desenfocado, perspectiva). Prohibido el sombreado plano tipo toon y los contornos negros que la hacen parecer 2D.
- Formatos:
  - YouTube 1280x720 (16:9): texto grande de 2-4 palabras, cara con emoción, alto contraste; legible en pequeño.
  - TikTok 1080x1920: gancho en el centro; nada importante arriba, abajo ni en la franja derecha (botones).
  - Facebook 1080x1920: limpia y cálida, poco texto.
  - Instagram 1080x1920: lo importante dentro del centro 4:5 y legible en el recorte 1:1 del perfil.
- Replica la forma de las portadas del nicho. Texto verdad literal según el guion. Puede llevar el logo de la herramienta o marca del video; sin fotos de personas reales.
- Revisa cada PNG en su tamaño real y reducido antes de entregar.

## Evaluador

- Desde el 10 dic 2026 NO usa IA ni gasta tokens: las correcciones ya se hicieron antes (guion y animación).
- Junta la nota de los dos correctores en evaluacion.json.
- CHEQUEO TÉCNICO: archivo válido, audio presente, sin pantallas negras (>0,5 s), sin silencios (>1,2 s), sin saturación,
  con tiempos para subtítulos. Si falla → retener.txt (no se programa) y queda el motivo.
- ÍNDICE DE VIRALIDAD 0-100 (viralidad.json): gancho, ritmo de cambios de imagen (vs. el viral real), movimiento, duración
  ideal por red, notas de guion y animación, técnico.
- Viralidad REAL en YouTube: scripts/_Viralidad real.command (vistas/día vs. mediana del canal; guarda formatos ganadores).

### Pronunciación aprendida
- Siglas y palabras técnicas que ElevenLabs lee en inglés: API → «a, pe, i»; MP4 → «eme pe cuatro» (nunca «em pe»); render → «rénder» (sin [[en:]], con acento en la e). Están en marca/pronunciacion.txt.
- Números que terminan en «uno» delante de un sustantivo se acortan solos (pronounce.py): veintiún días, treinta y un años, veintiún mil, sesenta y un países; ante femenino: veintiuna toneladas, una vez. «Día veintiuno:» (sin sustantivo después) se queda igual.
- SIGLAS → PALABRA COMPLETA (regla explícita de Freddy, 9 dic 2026, 2ª vez): el guion (text y say) usa SIEMPRE la palabra completa: IA → inteligencia artificial, PC → computadora, GPU → tarjeta gráfica, CPU → procesador, EE. UU. → Estados Unidos. Nunca siglas deletreadas («i a», «pe ce»). Solo quedan siglas que son nombre propio sin forma larga usada (NASA, NBA, FIFA). Está en story_writer.py COMMON_RULES y como red de seguridad en marca/pronunciacion.txt.
- «IA» se graba como «inteligencia artificial» (marca/pronunciacion.txt): ElevenLabs a veces la lee «AIAA». Regla de Freddy (9 dic 2026): SIEMPRE «inteligencia artificial», nunca «i a»; «PC» SIEMPRE «computadora», nunca «pe ce»; «VRAM» se dice «vi ram».

## Programación y publicación

- HORARIO DESDE EL LUNES 21 DIC 2026 (Freddy, 16 dic; manda sobre las reglas de horario de abajo): YouTube 8:00 (resumen en español); TikTok: el mismo resumen EN INGLÉS (hora por definir con Freddy); Facebook reel 9:00 + meme 10:00 y reel 11:00 + meme 12:00 (2 videos de finanzas); Instagram 8:00 (el resumen), 9:00 y 11:00 (los de finanzas), con historia si existe. Instagram ya no tiene videos propios: reutiliza los 3 en español del día.
- REVISIÓN DE FREDDY (15 dic 2026): cada video terminado se le muestra a Freddy (video + texto) ANTES de programarlo; se programa solo con su OK. Los memes de Facebook también se le muestran.
- POST DE FACEBOOK = MEME (15 dic 2026): post_facebook.jpg sale de scripts/post_meme.py; la tarjeta (post_tarjeta.jpg) queda para las historias.
- ESTILO TUIT (Freddy, 17 dic 2026, ejemplos de @tvtoonsmx): el meme se ve como un tuit de Trendverso (foto de perfil, @trendversotv, texto negro normal, imagen con esquinas redondeadas y grano). Frase de vida adulta como confesión («A esta edad ya…») o ANTES // DESPUÉS en dos columnas con el mismo personaje en dos momentos.

- INSTAGRAM SIN POSTS (Freddy, 10 dic 2026): en Instagram solo se programan el reel y su historia. No se programan fichas ni posts de foto (en Facebook sí: reel + post + historia).

- Producción y publicación: 3 videos al día. Un despachador (launchd, cada hora de 7:00 a 22:00) arranca los videos
  (primero los de logs/lanzar.txt) hasta 3 por día, entre 7:00 y 20:00.
- Si el chequeo técnico pasa y Freddy lo aprueba, el video entra en la cola de publicación: uno al día por red, temprano (ver HORARIO), en el
  siguiente hueco libre.
- REEL + POST + HISTORIA (regla de Freddy, 9 dic 2026): cada video se publica en su red como reel/short, como un post fijo y como historia (Facebook: activar «Compartir en tu historia» al programar el reel; Instagram: historia aparte con historia.jpg 9:16; YouTube no tiene historias). POST DE FACEBOOK TIPO MEME (regla de Freddy, 15 dic 2026): la imagen del post es un meme gracioso con cuadros del propio video (scripts/post_meme.py a partir de «post_meme» de descripciones.json: frase arriba tipo «Yo cuando…»/«POV:» o dos paneles «Lo que planeo / Lo que pasa»), sin plantillas con fotos de personas reales, sin jerga regional y sin inventar datos; el texto «facebook_post» es corto (chiste + 2-3 líneas útiles + pregunta). La tarjeta queda como post_tarjeta.jpg y sigue usándose para la historia. El post habla de lo mismo que se habla en el video (no tiene que ser animado): tarjeta 4:5 (post_facebook.jpg, hecha con scripts/post_facebook.py a partir de «post_tarjeta» de descripciones.json, fondo = miniatura de Blender) + el texto «facebook_post». Facebook: publicación normal; Instagram: SOLO reel + historia (sin posts ni fichas desde el 10 dic 2026); YouTube: pestaña Publicaciones. El post sale el mismo día, unas horas después del video (post de Facebook a las 10:00, una hora después del reel).
- SOLO VIDEOS NUEVOS (Freddy, 13 dic 2026, 23:14): se programan solo los videos más recientes (estilo actual: poca voz, intro épica, sonido sincronizado). Nada de videos viejos para rellenar el calendario: se crean nuevos.
- META DEL CALENDARIO (13 dic 2026): primero un video por día y por red hasta el domingo en la mañana (YT 8:00, IG 8:00, FB 9:00); luego un segundo video por día en la tarde (hora por definir con Freddy).
- HORARIO DESDE EL 10 DIC 2026 (Freddy, 13:14): SOLO TEMPRANO, un video al día por plataforma: YouTube 8:00 a. m., Instagram 8:00 a. m., Facebook 9:00 a. m. (lo de la mañana es lo más visto). Nada a las 7:00 p. m. Los posts de Facebook a las 10:00.
- (Hasta el 20 dic) DESDE EL 8 DIC 2026 (regla de Freddy): un nicho por plataforma. Cada video lleva plataforma.txt (youtube, instagram o facebook) y se publica SOLO en esa red: YouTube desde Studio, Instagram como reel desde Business Suite (solo Instagram marcado), Facebook desde la cola. Freddy avisa cuándo producir y entonces se ponen 3 en cola, uno por plataforma. Lo programado antes del 8 dic se respeta.
- Instagram: al subir, buscar la opción «Reel de prueba» (solo para no seguidores) y usarla si aparece; anotar en publicados.json si se subió como prueba.
- Videos con personas reales o acusaciones: se retienen hasta que se verifica cada afirmación con la prensa.
- Si el revisor rechaza un video o se descarta: se avisa a Freddy con una notificación en el Mac y queda en
  videos/Para revisar/ (enlace a la carpeta y motivo en «LEEME - videos para revisar.md») para que él decida.
- Si Freddy pide publicar uno rechazado, se programa tal cual con «forzar» en la cola.
- Nunca se publica el video largo de Welopoai.
- Desde el 21 dic Instagram publica los videos en español de YouTube y Facebook (ver arriba). Sin marcas de agua de otras apps. Nada se programa solo (logs/no_programar.flag).


## Herramientas de Google (18 dic 2026, Freddy)

- INVESTIGAR (único trabajo de texto en Gemini): el Investigador busca en Google; el Verificador (Claude) también busca en la web y abren las páginas antes de afirmar un dato (cifras, fechas,
  estrenos y en qué plataforma se ve en Latinoamérica). Si no se confirma, no se dice.
- VIDEO (Veo / Gemini Omni, trendverso/veo.py): después de las tomas 3D y antes del animador. El agente «Director de tomas IA»
  escribe en inglés el prompt de cada toma: una sola acción al ritmo de la voz, un movimiento de cámara, sin texto, sin brillos,
  sin objetos nuevos, sin personas reales ni personajes con derechos.
  · Manual (GOOGLE_VEO=manual, por defecto): deja output/<video>/veo/referencia_N.png (primer cuadro limpio) + prompts.md;
    Freddy genera en Flow o en la app de Gemini y sube el clip desde el Studio (o scripts/veo_montar.py).
  · Auto (GOOGLE_VEO=auto + GEMINI_API_KEY): genera, el Revisor visual lo aprueba y reemplaza a la toma de Blender; con
    GOOGLE_IMAGENES=auto puede sumar UNA toma extra (imagen Nano Banana + video) en el gancho o el giro. Tope diario VEO_MAX_DIA.
  · Si Google falla o el revisor rechaza, el video sigue con Blender (la cola nunca se frena por Google).
- IMÁGENES (Nano Banana): para la toma extra y como proveedor de imágenes (IMAGE_PROVIDER=gemini); 9:16, sin texto ni logos.
- MÚSICA (Lyria, trendverso/musica_gemini.py): manual deja output/<video>/musica_prompt.txt para Flow Music (guardarla como
  musica/<energía>/cine-gem-*.mp3); auto genera una pista instrumental propia por video. Pistas propias: sin créditos CC BY.
- GASTO: nada de pago sin el sí de Freddy; topes por día en .env y registro en logs/gasto_google.json.
- PUBLICACIÓN: UNO por día por red (Facebook, YouTube, Instagram) hasta que Freddy avise de volver a dos. Programación
  automática del Studio en prueba (PUBLISH_DRY_RUN=true) hasta que Freddy la apruebe.

## Nombre de la cuenta

- En pantalla, voz y descripciones el usuario es SIEMPRE «@trendversotv» (regla de Freddy, 8 dic 2026). La marca «Trendverso» se puede nombrar, pero el usuario a seguir es @trendversotv.


## Intro tráiler

Cuando el video se lanza con TV_INTRO_TRAILER=1 (Freddy, 14 dic 2026), en TODAS las plataformas:
- ESCENA 1 = SOLO LA FRASE DE INICIO (el gancho). Tras ella quedan ~5 s SIN VOZ (TV_PAUSA_GANCHO=5).
- En esos 5 s: la música épica sube MUY RÁPIDO (~0,7 s) hasta MUY ALTA y se mantiene. Montaje tipo tráiler: el TÍTULO grande (en YouTube, el de la película) y 5-7 planos rápidos (0,6-0,9 s) de lo que viene, cortes en el pulso de la música, palabras sueltas grandes con golpe y un whoosh/swipe/impacto en cada corte (DIRECTOR: efectos en «sfx» dentro de la ventana, cada 0,5 s).
- El último plano termina en «stop» 0,4 s antes de que vuelva la voz y entra la pista del video con un «drop». Después empieza el contenido.

## Poca voz (prueba)

Solo cuando el video se lanza con TV_POCA_VOZ=1 (Freddy, 13 dic 2026: «menos voz; que la animación, la música y los efectos
de sonido sean los protagonistas»). Esta sección MANDA sobre cualquier regla de duración o de palabras de las demás:
- GUION: 50-65 palabras en total (unos 22-28 s de voz), 6-7 escenas de 1-2 frases cortas y con golpe. La voz solo pone el
  gancho, las ideas clave y el remate; lo demás lo cuenta la imagen. Cierre: pregunta y pedido de seguir en UNA frase corta.
  Sin relleno, sin explicar lo que se ve.
- ESCENA 1 = SOLO LA FRASE DE INICIO (el gancho, una frase corta). Así, tras el gancho queda un espacio de ~3 s SOLO DE
  MÚSICA ÉPICA (sube) con la transición; justo antes de que vuelva la voz, corte y entra la pista del video (Freddy, 13 dic 2026).
  El animador usa ese espacio para el título grande / la transformación más fuerte del video.
- INTRO TRÁILER (prueba, Freddy 14 dic 2026): tras la frase de inicio quedan ~5 s SIN VOZ (TV_PAUSA_GANCHO=5) con la música
  épica SUBIENDO MUY RÁPIDO (en ~0,7 s) hasta MUY ALTA y se mantiene (+9 dB, más fuerte que los efectos; Freddy 14 dic 08:57-08:59). Ahí va un MONTAJE TIPO TRÁILER: 5-7 planos rápidos (0,6-0,9 s cada uno) de lo que viene en el video, cortes
  secos o whip pans en el pulso de la música, palabras sueltas grandes (1-2 palabras) con golpe, y un whoosh/swipe/impacto
  en cada corte (DIRECTOR: pon esos efectos en «sfx» dentro de la ventana; ahí se permiten cada 0,5 s). El último plano
  termina en «stop» 0,4 s antes de que vuelva la voz y entra la pista del video con un «drop». Recién entonces empieza el
  contenido.
- ENTRE ESCENAS hay unos 3 s SIN VOZ (SCENE_PAUSE=3): son los momentos del sonido y la animación. El video dura unos 45-50 s.
- (YA NO APLICA desde el 17 dic 2026: los resúmenes de YouTube van con NARRACIÓN CONTINUA, ver Investigador) EXCEPCIÓN YOUTUBE (resúmenes de películas, Freddy 15 dic 2026): poca voz pero DINÁMICO y más largo. GUION de 160-220 palabras (unos 70-95 s de voz) en 10-14 escenas de 1-3 frases cortas, con ritmo de tráiler: cada escena avanza la trama (quién, conflicto, giros, final). Huecos de ~2,5 s entre escenas (SCENE_PAUSE=2.5) para la acción visual, la música y los efectos. Total 110-170 s (nunca más de 3 min). Nunca una escena larga hablada; si la trama no cabe, se resume más, no se habla más seguido.
- PRODUCTOR: plan pensado como videoclip: qué pasa en cada momento instrumental (transformación, momento firma, montaje),
  con la emoción de la música por partes.
- DIRECTOR/SONIDO: en cada hueco sin voz, la música sube («swell») y cae al menos un efecto con su evento visible; antes de la
  escena del giro, «stop» y «drop». Más efectos que lo normal (8-12), siempre sincronizados con algo en pantalla.
- ANIMADOR: los huecos sin voz son el centro del video: transformaciones, cámara de cine, títulos de 1-3 palabras con golpe
  al ritmo, nunca una imagen quieta. Cada frase de la voz tiene su imagen, pero lo más espectacular va en los huecos.


## Reglas de Meta Insights (18 dic 2026)

- **Duración ideal en Reels (Facebook e Instagram):** superar los **60 segundos** (`TARGET_SECONDS=65-80`, +32 % de vistas según métricas reales del canal).
- **Descripciones cortas y de alta calidad (< 400 caracteres):** evitar muros de texto o exceso de hashtags; ir directo al gancho, aportar una frase de valor y cerrar con pregunta/CTA corto para impulsar el *Like rate* y el indicador *Content quality*.
- **Subtítulos cerrados (`subtitles.srt`):** generar siempre `subtitles.srt` y adjuntarlo automáticamente al programar/publicar Reels.
- **Miniatura obligatoria:** cada publicación usa la miniatura generada para esa red (`miniaturas/miniatura_<red>.png` o `miniatura.png`).
