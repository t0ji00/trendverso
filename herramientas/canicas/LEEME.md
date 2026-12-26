# Canicas con Three.js
- `trendverso/satisfactorio/sat.c` calcula piezas, canicas y cámara; `motor/exporta.c` lo escribe por cuadro y `src/` lo dibuja (1080x1920, 60 cuadros por segundo).
- `motor/melodia.h`: la canica principal sigue la melodía. `motor/voces_mundo.h`: una canica más por el acompañamiento y otra por el bajo. `src/sat.rs` (`envolver`) los mete en cada mundo.
- Cada mundo son tres archivos en `trendverso/satisfactorio/escenas/`: `.h` (recorrido y piezas), `.glsl` (piso y cielo) y `.json` (ficha). La guía del creador es `textos/creador.encargo.txt`.
- `trendverso probar-mundo`, dentro de la carpeta del mundo, mide golpes, choques y encuadre y deja `hoja.png` y `movimiento.png`.
- Se instala con `npm ci`. El paquete de dibujo se rehace solo en `salidas/bundle` cuando cambia `src/`.
