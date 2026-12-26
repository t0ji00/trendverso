# Generador del juego de manos (22 dic 2026)
Crea las imágenes de `animador-remotion/public/manos/` que usa `src/kit/manos.tsx`. Solo hace falta para AGREGAR poses; los videos no lo ejecutan.
Base anatómica: malla y huesos de MakeHuman (licencia CC0), de github.com/makehumancommunity/makehuman, carpeta `makehuman/data`:
`3dobjs/base.obj`, `rigs/default.mhskel`, `rigs/default_weights.mhw`, `targets/macrodetails/caucasian-{female,male}-young.target` → en `mh/`.
Se usa solo la mano y se dibuja en 2D (estilo C). Orden: compilar `ras.c` a `ras.so`, ajustar las rutas de `mano.py` y `exporta.py`, definir la pose en
`poses_c.py` y correr `exporta.py uno <pose>`. Los datos de cada pose (muñeca, ángulo, hueco del objeto) van en `DATOS` de `manos.tsx`.
