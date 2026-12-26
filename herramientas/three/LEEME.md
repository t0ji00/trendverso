# Dibujo con Three.js
`dibuja.sh /ruta/video3d [--muestras 32] [--tomas T01,T05]` lee `guion.py` y `tomas.json` y escribe `cuadros/fNNNNN.jpg`. Se puede retomar. Código 0 solo si están todos los cuadros; si no, el motivo queda en `video3d/error_three.log`.

- `exporta.py`: Blender arma la toma y la saca a glTF con cámara, luces y materiales. Avisa con `RAROS` si algo no tiene equivalente.
- `src/motor.ts`: dibuja. Cada cuadro promedia varias pasadas (bordes, enfoque, movimiento y sombras suaves).
- `encargo.txt`: lo que se pide de más al agente que escribe las tomas.
- Entorno: `BLENDER`, `TV_POLYHAVEN`, `THREE_CARRILES` (navegadores a la vez, 2). La primera vez instala sus paquetes con `npm ci`.
