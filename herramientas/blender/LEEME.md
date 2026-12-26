# Ayudas para las tomas 3D de Blender (22 dic 2026, el autor)

| Carpeta | Qué es | Origen y licencia |
|---|---|---|
| `polyhaven/` | 10 cielos HDRI y 20 texturas reales (`hoja.jpg` los muestra, `catalogo.json` los lista) | Poly Haven, CC0: uso comercial libre |
| `ph.py` | Pone un cielo o una textura en una línea (`ph.cielo`, `ph.textura`) | Nuestro |
| `guias/camara/` | Skill «animation-direction»: lentes, movimientos de cámara, ritmo, peso | github.com/DisturbedMediaGroup/claude-animation-skill @ f7db48f · MIT |
| `guias/modelado/` | Skill «blender»: geometría, detalle, materiales, luces | github.com/MartinRapcan/blender-claude-skill @ ae55304 · MIT |

Las imágenes no se suben a GitHub. Para bajarlas en otra máquina: `python3 herramientas/blender/polyhaven/descargar.py`.

## Cómo se usan
`trendverso/toma3d.py` (`preparar_ayudas`) copia todo a la carpeta de cada toma y de las miniaturas. El agente no tiene internet para esto:
solo usa lo que ya está bajado.

## Revisión de seguridad (22 dic 2026)
- Descargas: solo https a dos dominios de Poly Haven, solo .jpg y .hdr (nunca .blend, que puede llevar código), con tamaño y MD5 verificados.
- Skills: copias fijas de los commits de arriba; no se actualizan solas. Sin red, sin subprocess, sin eval/exec, sin leer .env ni claves,
  sin caracteres ocultos ni instrucciones raras. No se copiaron sus tests ni sus flujos de GitHub.
- Probadas en Blender 5.3: `modelado` pasa sus pruebas. `camara` fallaba (usaba `action.fcurves`, eliminado en 5.x) y se corrigió en
  `scripts/anim_lib.py` (función `_fcurves`). Si se actualiza la skill, repetir la revisión y ese arreglo.
