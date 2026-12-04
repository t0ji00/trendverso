# Lecciones de Trendverso (se actualizan solas después de cada video)

## Animación y dibujo
- CONTRASTE OBLIGATORIO: ningún texto en marrón, gris u oscuro sobre fondo similar; usar blanco/crema sobre oscuro o negro sobre claro; añadir caja o contorno si el fondo cambia; textos secundarios ≥ 36 px.
- CERO IMÁGENES CONGELADAS: cada escena debe tener movimiento continuo (parallax, personaje animado, partículas, cámara o elemento en movimiento); eliminar antes de exportar cualquier escena que no pueda animarse correctamente.
- Escenarios completos en 3 planos con parallax y luz acorde a la hora del día; personajes grandes en primer plano; nunca fondo oscuro con figuras pequeñas ni diagramas sueltos.
- Personajes por capas nivel referencias de marca: ojos con brillo y parpadeo, 4-5 bocas sincronizadas con la voz, ropa con pliegues, manos expresivas y sombra en el suelo.
- Cada frase del guion tiene su propia pose y expresión que actúa lo que se dice; ningún personaje rígido ni flotando; respiración y movimiento secundario siempre activos.
- Textos nunca cortados ni tapados por la mascota o los subtítulos; contadores animados terminan mostrando el dato exacto del guion; subtítulos siempre con la ortografía real de los nombres (nunca la versión fonética del campo 'say').
- El tema del video en letras grandes al inicio (primeros 3 s); marca de agua de Trendverso visible durante toda la pieza y posicionada en y ≥ 250 si hay tarjetas de título en y ≈ 200.
- Cada video inventa sus personajes según la historia (sin elenco ni presentador fijo); personajes con personalidad propia y espontánea; la voz del narrador puede variar según el tono.
- En la serie «Camino a Doomsday»: sin personajes ni logos de Marvel; usar siluetas propias, fichas y líneas de tiempo; mejorar animación, música e imágenes en cada capítulo respecto al anterior.
- Si hay foto real en refs.json, mostrarla enmarcada entre 2 y 5 s con crédito legible en pantalla.

## Voz y sonido
- PAUSAS CRÍTICAS (problema recurrente caps 6, 7 y 8): ninguna pausa mayor a 0,7 s dentro de una misma escena; verificar CADA escena con forma de onda antes de exportar y regrabar si se supera el límite; dejar exactamente 0,6 s de respiro entre escenas.
- Antes de generar la voz, escribir fonéticamente en el campo 'say' TODOS los nombres en inglés, títulos, frases en inglés, marcas y siglas; escuchar el resultado con auriculares y corregir antes de exportar.
- Escribir los números en palabras en el campo 'say' para evitar lecturas erróneas (ej. '1' → 'uno', '2022' → 'dos mil veintidós').
- Las frases con signos de puntuación internos (dos puntos, comillas, interrogaciones) deben escribirse fonéticamente completas en 'say' para que la voz las lea con la entonación correcta.
- Revisar especialmente listas de nombres propios encadenados (actores, directores); escribir cada nombre fonéticamente y separar con comas explícitas en el campo 'say'.
- Después de generar la voz, comparar palabra por palabra con el guion original; cualquier discrepancia obliga a regrabar esa frase antes de exportar.
- Los efectos de sonido nunca se superponen ni tapan la voz del narrador ni los diálogos.
- Música acorde al tema: suspenso para crímenes/misterios, inspiradora para hazañas, tranquila para videojuegos/cine; volumen siempre por debajo de la voz.

## Guion
- DURACIÓN OBLIGATORIA entre 60 y 110 s (≈ 175–320 palabras); verificar TARGET_SECONDS y contar palabras antes de exportar.
- GANCHO DE ≤ 12 PALABRAS: abrir una pregunta clara o tensión inmediata con urgencia y empoderamiento; nunca descriptivo ni expositivo; maximizar impacto emocional en capítulos finales o de serie; el gancho y la miniatura deben ser verdad literal, sin dobles lecturas.
- La primera palabra en el segundo 0; sin silencios iniciales ni presentaciones del tipo «Capítulo X de la serie».
- CONEXIÓN NARRATIVA ESPECÍFICA: cada elemento mencionado (película, personaje, evento) debe tener su vínculo concreto con el tema central explicado en la misma frase; prohibido frases vagas como 'entra al MCU listo para chocar' sin especificar qué conflicto, tecnología o rol los une.
- CONSISTENCIA NUMÉRICA INTERNA: si un beat menciona una cifra o fecha, todos los demás beats y el cierre deben decir exactamente lo mismo; copiar las cifras directamente de la fuente, nunca redondear de memoria.
- Verificar CADA fecha, cifra y cita con el verificador antes de incluirla; si no confirma las palabras exactas, reformular en estilo indirecto con fuente.
- Los superlativos («el primero», «el único», «el más») y juicios de valor («fracasó», «sin éxito») siempre respaldados con fuente explícita; cuando un film 'fracasó', especificar si fue fracaso crítico, comercial o ambos y verificar cifras de taquilla.
- CLARIDAD NARRATIVA: evitar referencias vagas como «lo repitieron» o «hicieron lo mismo»; especificar siempre quién hizo qué, dónde y cuándo dentro de la misma frase.
- Nunca poner frases textuales en boca de personas reales sin fuente exacta verificada; en caso de duda reformular: 'X dijo en Y que…'
- Presentar al protagonista con nombre completo en los primeros 10 s; preferir casos polémicos o hazañas de personajes famosos a noticias de actualidad genéricas; cada video de serie debe documentar explícitamente en qué mejoró respecto al capítulo anterior antes de entregar.
