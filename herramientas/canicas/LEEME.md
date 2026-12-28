# Canicas con Three.js
- `trendverso/satisfactorio/sat.c` calcula piezas, canicas y cámara; `motor/exporta.c` lo escribe por cuadro y `src/` lo dibuja (1080x1920, 60 cuadros por segundo).
- `motor/melodia.h`: la canica principal sigue la melodía. `motor/voces_mundo.h`: una canica más por el acompañamiento y otra por el bajo. `src/sat.rs` (`envolver`) los mete en cada mundo.
- Cada mundo son tres archivos en `trendverso/satisfactorio/escenas/`: `.h` (recorrido y piezas), `.glsl` (piso y cielo) y `.json` (ficha). La guía del creador es `textos/creador.encargo.txt`.
- `trendverso probar-mundo`, dentro de la carpeta del mundo, mide golpes, choques y encuadre y deja `hoja.png` y `movimiento.png`.
- Se instala con `npm ci`. El paquete de dibujo se rehace solo en `salidas/bundle` cuando cambia `src/`.
- `motor/momentos.h` escoge las notas altas y los tramos con la partitura; `motor/momentos_mundo.h` mueve las piezas y suaviza la cámara; `motor/fuegos.h` hace el inicio y los fuegos. `motor/camara.c` y `camara.py` miden el giro: aceleración menor de 20.
- Calidad (27 dic 2026): se dibuja casi sin pérdida y la copia que se sube va a CRF 14 (tope 22 Mbps en 1080). TikTok recibe el archivo completo (Buffer admite 1 GB, en trozos de 50 MB). Con el archivo vacío `logs/satisfactorio/GRANDE`, el siguiente video se dibuja en 1440x2560: `video_youtube.mp4` va a YouTube y `video.mp4` (1080) a las demás; al terminar se borra solo.
- Cada mundo guarda sus notas y tiempos junto a su código (`.partitura.txt`, `.plan.json`) para el video horizontal de 10 mundos.
