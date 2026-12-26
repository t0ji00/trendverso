"""Deja listas las imágenes de referencia y los prompts para generar tomas con Veo (app de Gemini o Flow).
18 dic 2026 (el autor). Una referencia por cada toma 3D del video (toma3d/tomas.json):
  veo/referencia_N.png  primer cuadro limpio de la toma (1080x1920, sin subtítulos ni rótulos)
  veo/prompts.md        el prompt de cada toma, listo para pegar, con dónde cae en el video

Uso: python3 scripts/veo_referencias.py output/<carpeta>
Después: generar en Gemini (Video, 9:16, adjuntar la referencia), guardar el clip en veo/
y montarlo con scripts/veo_montar.py output/<carpeta> veo/<clip>.mp4 --toma N [--prueba]
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PLANTILLA = """Animate this exact image. Same 3D toy-like style, same colors, lighting and composition. Vertical 9:16.
Action: {accion}
Camera: {camara}
Keep every existing object exactly as it is. No sparkles, no magic particles, no glitter, no text, no letters,
no logos, no real people, no new objects except the ones in the action. Smooth natural motion, no morphing,
no cuts. No music, no dialogue."""


def main():
    D = Path(sys.argv[1])
    D = D if D.is_absolute() else ROOT / D
    tomas = json.loads((D / "toma3d" / "tomas.json").read_text(encoding="utf-8"))
    (D / "veo").mkdir(exist_ok=True)
    md = [f"# Tomas para Veo: {D.name}\n",
          "En la app de Gemini: Video, formato 9:16, adjuntar la referencia y pegar el prompt.",
          "Guardar el clip en esta carpeta y montarlo con scripts/veo_montar.py.\n"]
    for n, t in enumerate(tomas, 1):
        src = D / "toma3d" / f"toma3d_{n}.mp4"
        if not src.exists():
            continue
        ref = D / "veo" / f"referencia_{n}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-frames:v", "1", str(ref)], check=True)
        desc = t.get("descripcion", "")
        md += [f"## Toma {n} (escena {t.get('escena')}, segundos {t.get('t0')}–{t.get('t1')})\n",
               f"Imagen: `referencia_{n}.png`\n",
               f"Qué pasa en el guion: {desc}\n",
               "Prompt (cambia ACTION y CAMERA si hace falta, en inglés funciona mejor):\n",
               "```",
               PLANTILLA.format(accion="[describe in English the main action above, ONE clear action]",
                                camara="[ONE move, e.g. slow push-in]"),
               "```\n"]
    (D / "veo" / "prompts.md").write_text("\n".join(md), encoding="utf-8")
    print("Listo:", D / "veo")


if __name__ == "__main__":
    main()
